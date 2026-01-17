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

    if not User.objects.filter(email=email).exists():
        print(f"Creating superuser: {email}")
        User.objects.create_superuser(email=email, password=password)
        print("Superuser created successfully.")
    else:
        print(f"Superuser {email} already exists.")

if __name__ == "__main__":
    create_superuser()
