import firebase_admin
from firebase_admin import credentials, firestore, auth
import os
from dotenv import load_dotenv

load_dotenv()

def initialize_firebase():
    """Initialize Firebase Admin SDK"""
    try:
        if not firebase_admin._apps:
            service_account_path = os.environ.get('FIREBASE_SERVICE_ACCOUNT_PATH')
            print(f"Service account path from env: {service_account_path}")

            if service_account_path and os.path.exists(service_account_path):
                print(f"Found service account file at: {service_account_path}")
                cred = credentials.Certificate(service_account_path)
                firebase_admin.initialize_app(cred)
                print("Firebase initialized successfully with service account file!")
                return True
            else:
                print("Service account file not found or path not set correctly.")

                # Check if all required env vars are set for Firebase
                required_vars = [
                    'FIREBASE_PROJECT_ID',
                    'FIREBASE_PRIVATE_KEY_ID', 
                    'FIREBASE_PRIVATE_KEY',
                    'FIREBASE_CLIENT_EMAIL',
                    'FIREBASE_CLIENT_ID',
                    'FIREBASE_CLIENT_X509_CERT_URL'
                ]

                missing_vars = [var for var in required_vars if not os.environ.get(var)]
                if missing_vars:
                    print(f"Firebase environment variables missing: {missing_vars}")
                    print("Firebase will not be initialized. App will work with SQLite only.")
                    return False

                # Prepare private key with newline characters fixed
                private_key = os.environ.get('FIREBASE_PRIVATE_KEY')
                if private_key:
                    private_key = private_key.replace('\\n', '\n')
                else:
                    print("FIREBASE_PRIVATE_KEY is missing or empty.")
                    return False

                cred = credentials.Certificate({
                    "type": "service_account",
                    "project_id": os.environ.get('FIREBASE_PROJECT_ID'),
                    "private_key_id": os.environ.get('FIREBASE_PRIVATE_KEY_ID'),
                    "private_key": private_key,
                    "client_email": os.environ.get('FIREBASE_CLIENT_EMAIL'),
                    "client_id": os.environ.get('FIREBASE_CLIENT_ID'),
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                    "client_x509_cert_url": os.environ.get('FIREBASE_CLIENT_X509_CERT_URL')
                })

                firebase_admin.initialize_app(cred)
                print("Firebase initialized successfully with environment variables!")
                return True

        # Firebase already initialized
        return True

    except Exception as e:
        print(f"Firebase initialization error: {e}")
        print("Firebase will not be initialized. App will work with SQLite only.")
        return False

def get_firestore_db():
    """Get Firestore database instance"""
    try:
        return firestore.client()
    except Exception as e:
        print(f"Firestore error: {e}")
        return None

def create_user_in_firebase(email, password, username):
    """Create a new user in Firebase Authentication"""
    try:
        user = auth.create_user(
            email=email,
            password=password,
            display_name=username
        )
        return user.uid
    except Exception as e:
        print(f"Firebase user creation error: {e}")
        return None

def verify_firebase_token(id_token):
    """Verify Firebase ID token"""
    try:
        decoded_token = auth.verify_id_token(id_token)
        return decoded_token
    except Exception as e:
        print(f"Token verification error: {e}")
        return None

def save_user_data_to_firestore(user_id, user_data):
    """Save user data to Firestore"""
    try:
        db = get_firestore_db()
        if db:
            db.collection('users').document(user_id).set(user_data)
            return True
        return False
    except Exception as e:
        print(f"Firestore save error: {e}")
        return False

def save_interview_session_to_firestore(user_id, session_data):
    """Save interview session data to Firestore"""
    try:
        db = get_firestore_db()
        if db:
            db.collection('interview_sessions').add({
                'user_id': user_id,
                'timestamp': firestore.SERVER_TIMESTAMP,
                **session_data
            })
            return True
        return False
    except Exception as e:
        print(f"Interview session save error: {e}")
        return False
