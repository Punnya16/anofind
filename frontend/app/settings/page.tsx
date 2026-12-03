import { Shell } from '../../components/Shell';

export default function Settings() {
  return <Shell>
    <div className="eyebrow">ANOFIND / Settings</div>
    <h1 className="title">Settings</h1>
    <div className="grid two" style={{ marginTop: 20 }}>
      <div className="card"><h2 style={{ fontSize: 15 }}>Local processing</h2><p className="subtle">Datasets, analysis history and generated files are stored on this computer in the backend data directory.</p><span className="badge green">SQLite · Local files</span></div>
      <div className="card"><h2 style={{ fontSize: 15 }}>AI diagnosis</h2><p className="subtle">Set GEMINI_API_KEY in the backend environment to enable external explanations. ANOFIND sends structured finding summaries only; source rows are not sent by default.</p><span className="badge amber">Gemini key optional</span></div>
    </div>
  </Shell>;
}
