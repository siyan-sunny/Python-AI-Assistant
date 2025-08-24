from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
import fitz  # PyMuPDF
import os

# Initialize FastAPI
app = FastAPI()

# Enable CORS (so Node.js can call this API)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to your domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Groq API configuration
API_KEY = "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"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_NAME = "llama3-70b-8192"

# Path to your resume PDF on the server
RESUME_PATH = "/app/resume.pdf"

conversation_memory = []

# Request schema (only question now)
class ChatRequest(BaseModel):
    question: str

# ✅ Function: Extract text from PDF
def extract_text_from_pdf(file_path: str) -> str:
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Resume file not found on server.")
    
    try:
        doc = fitz.open(file_path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text.strip() if text else "No text found in resume."
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error parsing PDF: {str(e)}")

# ✅ Function: Call Groq API
def chat_with_llama(resume_content: str, question: str) -> str:
    conversation_memory.append({"role": "user", "content": question})
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    prompt = f"""
You are a professional career assistant. You have access to the full resume content of a candidate below.
Use this information to answer the user's question accurately, concisely, and in a professional tone.Answer the question in 2–4 concise sentences.
If the user says a casual greeting (e.g., "Hi", "Hello", "Hey"), respond naturally with a friendly greeting(without mentioning the resume) and avoid giving a full resume summary.Do NOT generate unnecessary information if the question is unrelated to the resume.

Resume Content:
{resume_content}
Instructions:
1. Answer the question in 2–4 concise sentences or bullet points.
2. Do NOT start the answer with "Based on the provided resume" or similar phrases.
3. Highlight only the most important and relevant responsibilities or achievements.
4. Avoid unnecessary details or overly long explanations.
5. Highlight relevant experience, skills, and achievements.
6. Use bullet points when summarizing multiple items.
7. Be concise but informative.
8. Do NOT make up information; only use what is in the resume.
95. Answer as if you are advising an HR professional or recruiter.

User Question:
Question: {question}
Answer:
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "system", "content": "You are a helpful AI assistant specialized in resumes."},
            {"role": "user", "content": prompt},*conversation_memory 
        ],
        "max_tokens": 500,
        "temperature": 0.7
    }

    response = requests.post(GROQ_URL, headers=headers, json=payload)

    if response.status_code != 200:
        raise HTTPException(status_code=response.status_code, detail=response.text)

    data = response.json()
    return data["choices"][0]["message"]["content"]

    # Add AI response to memory
    conversation_memory.append({"role": "assistant", "content": answer})

    # Optional: Limit memory to last N messages
    if len(conversation_memory) > 10:
        conversation_memory.pop(0)

#  Chat Route
@app.post("/chat")
async def chat(request: ChatRequest):
    # Extract text from the fixed resume file
    resume_text = extract_text_from_pdf(RESUME_PATH)

    # Call AI model
    answer = chat_with_llama(resume_text, request.question)
    return {"answer": answer}
