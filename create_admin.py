import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'movie_scrape.settings')
django.setup()

from django.contrib.auth import get_user_model

def create_superuser():
    User = get_user_model()
    email = 'prajwaldhital851@gmail.com'
    password = 'Movie123@'

    user, created = User.objects.get_or_create(email=email)
    
    if created:
        print(f"Creating superuser: {email}")
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save()
        print("Superuser created successfully.")
    else:
        print(f"Superuser {email} already exists. Updating permissions and password.")
        user.set_password(password)
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.save()
        print("Superuser updated successfully.")

if __name__ == "__main__":
    create_superuser()
