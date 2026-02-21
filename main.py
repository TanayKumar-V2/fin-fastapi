from fastapi import FastAPI, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from datetime import datetime
from database import SessionLocal, engine, Base, TransactionDB
from fastapi.middleware.cors import CORSMiddleware

Base.metadata.create_all(bind=engine)

app = FastAPI()

origins = [
    "http://localhost:5173", 
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"], 
    allow_headers=["*"], 
)

API_KEY = "your-super-secret-key"

def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API Key")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

from pydantic import BaseModel

class TransactionCreate(BaseModel):
    amount: float
    description: str
    type: str  
    date: str

class TransactionResponse(TransactionCreate):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


@app.post("/transactions", response_model=TransactionResponse)
def create_transaction(transaction: TransactionCreate, db: Session = Depends(get_db)):
    db_item = TransactionDB(**transaction.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

@app.get("/transactions", response_model=List[TransactionResponse])
def get_transactions(category: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(TransactionDB)
    if category:
        query = query.filter(TransactionDB.description.contains(category))
    return query.all()

@app.get("/summary")
def get_summary(category: Optional[str] = None, db: Session = Depends(get_db)):
    income_query = db.query(func.sum(TransactionDB.amount)).filter(TransactionDB.type == "income")
    expense_query = db.query(func.sum(TransactionDB.amount)).filter(TransactionDB.type == "expense")
    
    if category:
        income_query = income_query.filter(TransactionDB.description.contains(category))
        expense_query = expense_query.filter(TransactionDB.description.contains(category))
        
    total_income = income_query.scalar() or 0.0
    total_expenses = expense_query.scalar() or 0.0
    
    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_balance": total_income - total_expenses
    }

@app.delete("/transactions/{transaction_id}")
def delete_transaction(
    transaction_id: int, 
    db: Session = Depends(get_db), 
    api_key: str = Depends(verify_api_key)
):
    transaction = db.query(TransactionDB).filter(TransactionDB.id == transaction_id).first()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")
    db.delete(transaction)
    db.commit()
    return {"message": "Deleted successfully"}