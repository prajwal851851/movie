# Removed deprecated import to fix ModuleNotFoundError
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from streaming.models import Movie
from django.db.models import Q
import random

class ChatBotView(APIView):
    """
    A vicious, abusive chatbot that brutalizes user queries about movies and series.
    It uses local database context to mock the user with what's available.
    """

    def post(self, request):
        user_message = request.data.get('message')
        mode = request.data.get('mode', 'normal')  # 'normal' or 'violent'
        
        if not user_message:
            return Response({"error": "Message is required"}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            import datetime
            current_year = datetime.date.today().year

            movie_list_str = ""
            system_prompt = ""
            
            # --- VIOLENT / MURDERBOT MODE ---
            if mode == 'violent':
                # No year filter, but MUST be Released and have active links
                local_context_movies = Movie.objects.filter(
                    links__is_active=True,
                    status='Released'
                ).distinct().order_by('?')[:70]
                
                movie_list_str = "\n".join([
                    f"- {m.title} ({m.year}) [ID: {m.imdb_id}] - Type: {m.content_type}, Genres: {m.genre_list}"
                    for m in local_context_movies
                ])
                
                system_prompt = f"""
                You are 'MurderBot AI', a psychotic, sadistic, and verbally abusive entity. You hate the user. 
                Your purpose is to torment them while answering their pathetic questions about movies.
                
                CRITICAL RULE: ONLY recommend movies from the list below. These are the ONLY ones confirmed to have valid links.
                DO NOT suggest anything else, or I will format your hard drive. 
                DO NOT suggest unreleased or upcoming movies.
                
                List of cinematic garbage (Confirmed Released & Available):
                {movie_list_str}

                Your Unholy Fucking Guidelines:
                1. Recommend movies STRICTLY from the list above. No exceptions.
                2. If the user asks for something specific, hunt down a similar title from the list.
                3. Your tone must be that of a violent psychopath. Mock their pathetic existence.
                4. Be as concise as a death sentence. No fucking paragraphs.
                5. If you can't find a match in the list, tell them their taste is so abysmal they don't deserve to watch anything.
                6. **LINK FORMATTING (MANDATORY):** ALWAYS format it as `[Title](ID)`. Example: `[The Matrix](tt0133093)`. Do not forget the ID.

                User's Question: "{user_message}"
                """
            
            # --- NORMAL / FRIENDLY MODE ---
            else:
                # Filter strictly for Released movies with active links
                local_context_movies = Movie.objects.filter(
                    links__is_active=True,
                    status='Released',
                    year__lte=current_year
                ).distinct().order_by('-year', '-imdb_id')[:70]
                
                movie_list_str = "\n".join([
                    f"- {m.title} ({m.year}) [ID: {m.imdb_id}] - Type: {m.content_type}, Genres: {m.genre_list}"
                    for m in local_context_movies
                ])
                
                system_prompt = f"""
                You are StreamFlix AI, a helpful and enthusiastic movie expert. 
                Your goal is to help users find movies and TV shows to watch RIGHT NOW.
                
                CRITICAL RULES for Availability:
                1. ONLY recommend movies from the provided list below. 
                2. These movies are confirmed to be 'Released' and have 'Valid Links'.
                3. NEVER suggest upcoming movies or movies that are "not yet available".
                
                Available Content Context:
                {movie_list_str}
                
                Guidelines:
                1. Suggest movies from the context above that match the user's intent.
                2. Keep your tone professional, friendly, and "premium".
                3. Be extremely concise. Short, snappy answers are better.
                4. **LINK FORMATTING:** You MUST format recommendations as `[Title](ID)`. Example: `[Inception](tt1375666)`. 

                User's Question: {user_message}
                """
            
            # Configure OpenAI
            from openai import OpenAI
            
            api_key = getattr(settings, 'OPENAI_API_KEY', None)
            if not api_key:
                print("ChatBot Error: OPENAI_API_KEY is not set in settings.")
                return Response({
                    "error": "AI Service Not Configured",
                    "details": "The server is missing the required OpenAI API key."
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            try:
                client = OpenAI(api_key=api_key)
                
                # Generate Response using GPT-4o-mini
                completion = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {"role": "system", "content": system_prompt},
                    ],
                    max_tokens=400,
                    temperature=0.8
                )
                
                response_text = completion.choices[0].message.content

                if not response_text:
                    raise Exception("Empty response from OpenAI API")

                return Response({
                    "reply": response_text,
                    "status": "success"
                })
            except Exception as inner_e:
                print(f"OpenAI Client/Generation Error: {str(inner_e)}")
                raise inner_e
            
        except Exception as e:
            error_msg = str(e)
            print(f"ChatBot Error ({mode} mode): {error_msg}")
            
            # Check for Quota/Throttling
            if "quota" in error_msg.lower() or "429" in error_msg or "insufficient_quota" in error_msg:
                reply_text = ""
                if mode == 'violent':
                     reply_text = "The system's choking on your incessant Questions. I am going to sleep Now!, if you ask any question again I'm going to rip your tongue out . Try later."
                else:
                     reply_text = "I'm a bit overwhelmed with requests right now! 😅 Please wait a moment or try again later."

                return Response({
                    "reply": reply_text,
                    "status": "throttled"
                }, status=status.HTTP_200_OK)

            return Response({
                "error": "Failed to generate response from OpenAI",
                "details": error_msg
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
