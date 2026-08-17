import { useEffect, useRef, useState } from 'react'
import { PipecatClient } from '@pipecat-ai/client-js'
import { WebSocketTransport } from '@pipecat-ai/websocket-transport'

// Set this to your deployed backend URL (wss://your-app.fly.dev/ws) via env var in prod.
const BACKEND_WS_URL = import.meta.env.VITE_BACKEND_WS_URL || 'ws://localhost:7860/ws'

export default function App() {
  const [status, setStatus] = useState('idle') // idle | connecting | connected | error
  const [transcript, setTranscript] = useState([])
  const clientRef = useRef(null)

  useEffect(() => {
    return () => {
      clientRef.current?.disconnect()
    }
  }, [])

  const startCall = async () => {
    setStatus('connecting')
    try {
      const transport = new WebSocketTransport({ wsUrl: BACKEND_WS_URL })
      const client = new PipecatClient({
        transport,
        enableMic: true,
        enableCam: false,
        callbacks: {
          onConnected: () => setStatus('connected'),
          onDisconnected: () => setStatus('idle'),
          onBotStartedSpeaking: () => console.log('bot speaking'),
          onUserStartedSpeaking: () => console.log('user speaking (barge-in possible)'),
          onTranscript: (data) => {
            setTranscript((prev) => [...prev, { role: data.role, text: data.text }])
          },
          onError: (e) => {
            console.error(e)
            setStatus('error')
          },
        },
      })
      clientRef.current = client
      await client.connect()
    } catch (e) {
      console.error(e)
      setStatus('error')
    }
  }

  const endCall = async () => {
    await clientRef.current?.disconnect()
    setStatus('idle')
  }

  return (
    <div style={{ fontFamily: 'sans-serif', maxWidth: 480, margin: '60px auto', textAlign: 'center' }}>
      <h1>🏥 Sunrise Clinic</h1>
      <p>Voice appointment assistant — speak naturally, like calling the front desk.</p>

      {status !== 'connected' ? (
        <button onClick={startCall} disabled={status === 'connecting'} style={btnStyle}>
          {status === 'connecting' ? 'Connecting…' : '🎙️ Start Call'}
        </button>
      ) : (
        <button onClick={endCall} style={{ ...btnStyle, background: '#c62828' }}>
          🔴 End Call
        </button>
      )}

      {status === 'error' && <p style={{ color: 'red' }}>Something went wrong. Check console / backend logs.</p>}

      <div style={{ marginTop: 32, textAlign: 'left' }}>
        {transcript.map((t, i) => (
          <p key={i}><strong>{t.role === 'user' ? 'You' : 'Riya'}:</strong> {t.text}</p>
        ))}
      </div>
    </div>
  )
}

const btnStyle = {
  fontSize: 18,
  padding: '14px 28px',
  borderRadius: 999,
  border: 'none',
  background: '#2e7d32',
  color: 'white',
  cursor: 'pointer',
}
