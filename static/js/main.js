const socket = io();
const video = document.getElementById('videoElement');
const canvas = document.getElementById('videoCanvas');
const ctx = canvas.getContext('2d');
const trustScoreValue = document.getElementById('trustScoreValue');
const circle = document.querySelector('.progress-ring__circle');
const alertOverlay = document.getElementById('alertOverlay');
const alertMessage = document.getElementById('alertMessage');
const alertList = document.getElementById('alertList');
const logContainer = document.getElementById('logContainer');
const statusText = document.getElementById('statusText');
const faceCountText = document.getElementById('faceCount');
const eyesCountText = document.getElementById('eyesCount');
const voiceStatusText = document.getElementById('voiceStatus');
const connectionStatus = document.getElementById('connectionStatus');
const toggleLogBtn = document.getElementById('toggleLogBtn');
const sidebar = document.getElementById('sidebar');
const sessionIdText = document.getElementById('sessionIdText');
const downloadReportBtn = document.getElementById('downloadReportBtn');

let activeSessionId = null;

const radius = circle.r.baseVal.value;
const circumference = radius * 2 * Math.PI;

circle.style.strokeDasharray = `${circumference} ${circumference}`;
circle.style.strokeDashoffset = 0;

const infractionText = {
    multiple_faces: 'Multiple faces detected',
    no_face: 'Candidate not visible',
    eyes_closed: 'Eyes closed for prolonged period',
    voice_detected: 'Voice/noise detected from device',
};

function setProgress(percent) {
    const offset = circumference - (percent / 100) * circumference;
    circle.style.strokeDashoffset = offset;
    trustScoreValue.textContent = `${percent}%`;

    if (percent < 50) {
        circle.style.stroke = 'var(--danger-color)';
    } else if (percent < 80) {
        circle.style.stroke = 'var(--warning-color)';
    } else {
        circle.style.stroke = 'var(--success-color)';
    }
}

function updateAlertList(activeInfractions = []) {
    alertList.innerHTML = '';

    if (!activeInfractions.length) {
        const li = document.createElement('li');
        li.className = 'muted';
        li.textContent = 'No active alerts';
        alertList.append(li);
        return;
    }

    activeInfractions.forEach((type) => {
        const li = document.createElement('li');
        li.textContent = infractionText[type] || type;
        alertList.append(li);
    });
}

function addLog(message, isViolation) {
    const div = document.createElement('div');
    div.className = `log-entry ${isViolation ? 'violation' : ''}`;
    const time = new Date().toLocaleTimeString();
    div.textContent = `[${time}] ${message}`;
    logContainer.prepend(div);

    if (logContainer.children.length > 30) {
        logContainer.removeChild(logContainer.lastChild);
    }
}

// Webcam stream
navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 } })
    .then((stream) => {
        video.srcObject = stream;

        setInterval(() => {
            if (video.readyState === video.HAVE_ENOUGH_DATA) {
                canvas.width = video.videoWidth;
                canvas.height = video.videoHeight;
                ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

                const dataURL = canvas.toDataURL('image/jpeg', 0.55);
                socket.emit('video_frame', { image: dataURL });
            }
        }, 400);
    })
    .catch((err) => {
        console.error('Error accessing webcam:', err);
        statusText.textContent = 'Camera access denied';
        addLog('Camera access denied', true);
    });

// Microphone-based voice/noise detection.
navigator.mediaDevices.getUserMedia({ audio: true })
    .then((stream) => {
        const audioContext = new (window.AudioContext || window.webkitAudioContext)();
        const source = audioContext.createMediaStreamSource(stream);
        const analyser = audioContext.createAnalyser();

        analyser.fftSize = 1024;
        source.connect(analyser);

        const dataArray = new Uint8Array(analyser.frequencyBinCount);
        setInterval(() => {
            analyser.getByteFrequencyData(dataArray);
            const average = dataArray.reduce((sum, value) => sum + value, 0) / dataArray.length;
            // conservative threshold to avoid fan noise; tune as needed.
            const voiceDetected = average > 28;
            socket.emit('voice_activity', {
                voice_detected: voiceDetected,
                loudness: Number(average.toFixed(2)),
            });
        }, 800);
    })
    .catch((err) => {
        console.warn('Microphone unavailable:', err);
        voiceStatusText.textContent = 'Voice: Unavailable';
        addLog('Microphone unavailable, voice monitoring disabled', false);
    });

socket.on('connect', () => {
    connectionStatus.textContent = 'Live';
    connectionStatus.style.background = 'var(--success-color)';
    statusText.textContent = 'Monitoring';
});

socket.on('session_started', (payload) => {
    activeSessionId = payload.session_id;
    sessionIdText.textContent = `Session: ${activeSessionId}`;
    addLog(`Session ${activeSessionId} started`, false);
});

socket.on('disconnect', () => {
    connectionStatus.textContent = 'Disconnected';
    connectionStatus.style.background = 'var(--danger-color)';
    statusText.textContent = 'Connection lost';
});

socket.on('proctor_result', (data) => {
    setProgress(data.trust_score);

    if (data.session_id && !activeSessionId) {
        activeSessionId = data.session_id;
        sessionIdText.textContent = `Session: ${activeSessionId}`;
    }

    faceCountText.textContent = `Faces: ${data.face_count}`;
    eyesCountText.textContent = `Eyes: ${data.eyes_detected || 0}`;
    voiceStatusText.textContent = `Voice: ${data.voice_detected ? 'Detected' : 'Quiet'}`;

    const activeInfractions = data.active_infractions || [];
    updateAlertList(activeInfractions);

    if (activeInfractions.length) {
        const firstType = activeInfractions[0];
        const msg = infractionText[firstType] || 'Infraction detected';

        alertOverlay.style.opacity = 1;
        alertMessage.textContent = msg;
        statusText.textContent = 'Action required';
        statusText.style.color = 'var(--danger-color)';
        addLog(msg, true);
    } else {
        alertOverlay.style.opacity = 0;
        statusText.textContent = 'Monitoring';
        statusText.style.color = 'var(--text-primary)';
    }
});

downloadReportBtn.addEventListener('click', () => {
    if (!activeSessionId) {
        addLog('Session not ready yet for report export', false);
        return;
    }

    const reportUrl = `/api/session/${activeSessionId}/report?format=csv`;
    window.open(reportUrl, '_blank');
    addLog(`Exported report for session ${activeSessionId}`, false);
});

toggleLogBtn.addEventListener('click', () => {
    sidebar.classList.toggle('sidebar-open');
});
