import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import Room, ChatMessage

class WatchPartyConsumer(AsyncWebsocketConsumer):
    # Module-level variable to track presence across instances in single-worker mode
    # For multi-worker, this should use Django Cache or Redis
    room_presence = {}

    async def connect(self):
        self.room_code = self.scope['url_route']['kwargs']['room_code']
        self.room_group_name = f'watch_party_{self.room_code}'
        self.user_email = self.scope['user'].email if self.scope['user'].is_authenticated else f"Guest_{self.channel_name[-5:]}"

        # Join room group
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        # Track presence
        if self.room_code not in self.room_presence:
            self.room_presence[self.room_code] = set()
        self.room_presence[self.room_code].add(self.user_email)

        await self.accept()

        # Notify others of join and send updated member list
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'presence_update',
                'action': 'join',
                'user': self.user_email,
                'members': list(self.room_presence[self.room_code])
            }
        )

    async def disconnect(self, close_code):
        # Remove from presence
        if self.room_code in self.room_presence:
            if self.user_email in self.room_presence[self.room_code]:
                self.room_presence[self.room_code].remove(self.user_email)
            
            # Broadcast leave
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'presence_update',
                    'action': 'leave',
                    'user': self.user_email,
                    'members': list(self.room_presence[self.room_code])
                }
            )

        # Leave room group
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    # Receive message from WebSocket
    # Track polls in-memory per room
    room_polls = {}

    async def receive(self, text_data):
        import datetime
        data = json.loads(text_data)
        action = data.get('action')

        if action in ['play', 'pause', 'seek']:
            await self.update_room_state(action, data.get('time', 0))
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'playback_event',
                    'action': action,
                    'time': data.get('time', 0),
                    'user': self.user_email
                }
            )
        elif action == 'heartbeat':
            await self.update_room_state('heartbeat', data.get('time', 0))
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'playback_event',
                    'action': 'heartbeat',
                    'time': data.get('time', 0),
                    'user': self.user_email
                }
            )
        elif action == 'reaction':
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'reaction_event',
                    'emoji': data.get('emoji', '❤️'),
                    'user': self.user_email
                }
            )
        elif action == 'set_status':
            status = data.get('status', '')
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'status_update',
                    'status': status,
                    'user': self.user_email
                }
            )
        elif action == 'poll_create':
            question = data.get('question', '')
            options = data.get('options', [])
            poll_id = f"poll_{int(datetime.datetime.now().timestamp())}"
            
            self.room_polls[self.room_code] = {
                'id': poll_id,
                'question': question,
                'options': {opt: [] for opt in options}, # option -> [user_emails]
                'active': True
            }
            
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'poll_update',
                    'poll': self.room_polls[self.room_code]
                }
            )
        elif action == 'poll_vote':
            option = data.get('option')
            if self.room_code in self.room_polls:
                poll = self.room_polls[self.room_code]
                # Remove previous votes by this user
                for opt in poll['options']:
                    if self.user_email in poll['options'][opt]:
                        poll['options'][opt].remove(self.user_email)
                
                # Add new vote
                if option in poll['options']:
                    poll['options'][option].append(self.user_email)
                
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'poll_update',
                        'poll': poll
                    }
                )
        elif action == 'ping_user':
            target_user = data.get('target')
            time = data.get('time')
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'user_ping',
                    'sender': self.user_email,
                    'target': target_user,
                    'time': time
                }
            )
        elif action == 'content_change':
            season = data.get('season', 1)
            episode = data.get('episode', 1)
            await self.update_room_content(season, episode)
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'room_content_change',
                    'season': season,
                    'episode': episode,
                    'user': self.user_email
                }
            )
        elif action == 'chat_message':
            message = data.get('message')
            msg_type = data.get('msg_type', 'user') # 'user' or 'progress'
            
            # BROADCAST FIRST, SAVE LATER - ensures high responsiveness and fail-safety
            await self.channel_layer.group_send(
                self.room_group_name,
                {
                    'type': 'chat_message',
                    'message': message,
                    'user': self.user_email,
                    'msg_type': msg_type,
                    'time': data.get('time')
                }
            )

            # Persist to DB if it's a normal message from an authenticated user
            if self.scope['user'].is_authenticated and msg_type == 'user':
                try:
                    await self.save_message(message)
                except Exception as e:
                    print(f"❌ Error saving chat message: {e}")

    # Handlers for social events
    async def poll_update(self, event):
        await self.send(text_data=json.dumps({
            'action': 'poll_update',
            'poll': event['poll']
        }))

    async def user_ping(self, event):
        await self.send(text_data=json.dumps({
            'action': 'ping',
            'from': event['sender'],
            'target': event['target'],
            'time': event.get('time')
        }))

    async def presence_update(self, event):
        # When a new person joins, send them the current poll if it exists
        if event['action'] == 'join' and self.room_code in self.room_polls:
            await self.send(text_data=json.dumps({
                'action': 'poll_update',
                'poll': self.room_polls[self.room_code]
            }))
            
        await self.send(text_data=json.dumps({
            'action': 'presence',
            'event': event['action'],
            'user': event['user'],
            'members': event['members']
        }))

    async def reaction_event(self, event):
        await self.send(text_data=json.dumps({
            'action': 'reaction',
            'emoji': event['emoji'],
            'user': event['user']
        }))

    async def status_update(self, event):
        await self.send(text_data=json.dumps({
            'action': 'status_update',
            'status': event['status'],
            'user': event['user']
        }))

    # Existing handlers
    async def playback_event(self, event):
        await self.send(text_data=json.dumps({
            'action': event['action'],
            'time': event['time'],
            'user': event['user']
        }))

    async def room_content_change(self, event):
        await self.send(text_data=json.dumps({
            'action': 'content_change',
            'season': event['season'],
            'episode': event['episode'],
            'user': event['user']
        }))

    # Receive chat message from room group
    async def chat_message(self, event):
        import datetime
        timestamp = datetime.datetime.now().strftime("%H:%M")
        await self.send(text_data=json.dumps({
            'action': 'chat_message',
            'message': event['message'],
            'user': event['user'],
            'msg_type': event.get('msg_type', 'user'),
            'timestamp': timestamp,
            'time': event.get('time')
        }))

    @database_sync_to_async
    def save_message(self, message):
        room = Room.objects.get(code=self.room_code)
        ChatMessage.objects.create(
            room=room,
            user=self.scope['user'],
            message=message
        )

    @database_sync_to_async
    def update_room_state(self, action, time):
        try:
            room = Room.objects.get(code=self.room_code)
            if action == 'play':
                room.is_playing = True
            elif action == 'pause':
                room.is_playing = False
            
            room.current_time = float(time)
            room.save()
            print(f"DEBUG: Room {self.room_code} updated -> playing: {room.is_playing}, time: {room.current_time}")
        except Exception as e:
            print(f"Error updating room state: {e}")

    @database_sync_to_async
    def update_room_content(self, season, episode):
        try:
            room = Room.objects.get(code=self.room_code)
            room.current_season = int(season)
            room.current_episode = int(episode)
            room.save()
        except Exception as e:
            print(f"Error updating room content: {e}")
