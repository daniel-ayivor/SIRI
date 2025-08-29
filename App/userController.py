from App.database import SessionLocal
from App.models import User
from App.auth import create_access_token
from App.utils import verify_password
from fastapi    import HTTPException, status
from App.utils import hash_password

def create_user(username: str, email: str, password: str):
    db = SessionLocal()
    try:
        # hash the plain password before saving
        hashed_pw = hash_password(password)

        user = User(
            username=username,
            email=email,
            hashed_password=hashed_pw
        )
        db.add(user)
        db.commit()
        db.refresh(user)   # refresh so we get the new user.id
        return user
    finally:
        db.close()
        
        
        
def get_user_by_username(username: str):
    db = SessionLocal()
    try:
        return db.query(User).filter(User.username == username).first()
    finally:
        db.close()      
        
         
def get_user_by_email(email: str):
    db = SessionLocal()
    try:
        return db.query(User).filter(User.email == email).first()
    finally:
        db.close()
        
def user_login(email: str, password: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
           
            )

        if not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )            

        # Generate JWT token
        access_token = create_access_token(data={"sub": str(user.id)})
        return {
            "access_token": access_token,
            "token_type": "bearer",
             user :{
            "id": user.id,
            "username": user.username,
            "email": user.email
        }}
    finally:
        db.close()


def reset_password(email: str, new_password: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found",
            )

        # Hash the new password before saving
        hashed_pw = hash_password(new_password)
        user.hashed_password = hashed_pw
        db.commit()
        return {"msg": "Password updated successfully"}
    finally:
        db.close()
               