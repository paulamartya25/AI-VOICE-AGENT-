let socket;
let mediaRecorder;
let audioChunks = [];
let isRecording = false;

const startBtn = document.getElementById('startBtn');
const statusDiv = document.getElementById('status');
let currentAudio = null; // Used for interruption logic

startBtn.onclick = async () => {
    if (!isRecording) {
        // Connect to WebSocket Gateway
        socket = new WebSocket(`ws://${window.location.host}/ws`);
        
        socket.onopen = async () => {
            statusDiv.innerText = "Status: Listening...";
            startBtn.innerText = "Stop & Send";
            isRecording = true;
            
            // Interruption Logic: Stop AI speaking if user starts recording [cite: 9]
            if (currentAudio) {
                currentAudio.pause();
                currentAudio = null;
            }
            
            // Capture Mic
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
            
            mediaRecorder.ondataavailable = event => {
                if (event.data.size > 0) audioChunks.push(event.data);
            };

            mediaRecorder.start();
        };

        // Handle Audio Playback from AI
        let playbackQueue = [];
        socket.onmessage = async (event) => {
            statusDiv.innerText = "Status: AI is speaking...";
            const audioBlob = new Blob([event.data], { type: 'audio/mp3' });
            const audioUrl = URL.createObjectURL(audioBlob);
            currentAudio = new Audio(audioUrl);
            
            currentAudio.play();
            
            currentAudio.onended = () => {
                statusDiv.innerText = "Status: Ready";
            };
        };

    } else {
        // Stop recording and transport audio to backend [cite: 8]
        mediaRecorder.stop();
        mediaRecorder.onstop = () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
            socket.send(audioBlob); 
            audioChunks = []; 
            
            statusDiv.innerText = "Status: Groq is thinking...";
            startBtn.innerText = "Start Speaking";
            isRecording = false;
        };
    }
};