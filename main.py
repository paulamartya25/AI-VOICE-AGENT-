import os
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from groq import AsyncGroq
from dotenv import load_dotenv
import edge_tts

load_dotenv()
groq_client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

app = FastAPI()

# System Design: Pathing
base_path = os.path.dirname(os.path.realpath(__file__))
static_dir = os.path.join(base_path, "static")

# --- RAG IMPLEMENTATION (Bonus) ---
# Load the knowledge base once when the server starts
knowledge_path = os.path.join(base_path, "data", "knowledge.txt")
try:
    with open(knowledge_path, "r") as f:
        KNOWLEDGE_BASE = f.read()
    print("RAG System: Knowledge Base Loaded Successfully")
except FileNotFoundError:
    KNOWLEDGE_BASE = "No specific knowledge provided."
    print("RAG System: Warning - No knowledge.txt found")

@app.get("/")
async def get_index():
    return FileResponse(os.path.join(static_dir, "index.html"))

app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("System: Client Connected via WebSocket")
    
    try:
        while True:
            audio_bytes = await websocket.receive_bytes()
            
            try:
                # A. Speech-to-Text (STT)
                audio_file = ("audio.webm", audio_bytes)
                transcription = await groq_client.audio.transcriptions.create(
                    file=audio_file,
                    model="whisper-large-v3"
                )
                user_text = transcription.text
                print(f"User said: {user_text}")
                
                if not user_text.strip():
                    continue

                # B. LLM with RAG Injection
                # We inject the KNOWLEDGE_BASE into the system prompt so the AI acts on it
                system_prompt = f"""
                You are a helpful, conversational voice assistant. 
                Keep responses under 2 sentences to minimize latency.
                Use the following knowledge base to answer the user's questions accurately:
                {KNOWLEDGE_BASE}
                """

                chat_completion = await groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_text}
                    ],
                    model="llama-3.1-8b-instant",
                )
                ai_text = chat_completion.choices[0].message.content
                print(f"AI Response: {ai_text}")

                # C. Text-to-Speech (TTS) with Buffering
                communicate = edge_tts.Communicate(ai_text, "en-US-AriaNeural")
                full_audio_bytes = b"" 
                
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        full_audio_bytes += chunk["data"]
                
                await websocket.send_bytes(full_audio_bytes)

            except Exception as ai_error:
                print(f"AI Pipeline Error: {ai_error}")

    except WebSocketDisconnect:
        print("System: Client Disconnected")
        
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)