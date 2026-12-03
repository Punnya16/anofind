'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Activity, Bell, Clock, Database, FileText, GitCompareArrows, LayoutDashboard, Settings, ShieldCheck, Upload } from 'lucide-react';

const links = [
  ["Overview", "/", LayoutDashboard], ["Datasets", "/datasets", Database],
  ["Upload data", "/upload", Upload], ["Data profiling", "/profiling", Database],
  ["Data quality", "/quality", ShieldCheck], ["Anomaly detection", "/anomalies", Activity],
  ["Drift monitoring", "/drift", GitCompareArrows], ["AI diagnosis", "/ai", Activity],
  ["Cleaning", "/cleaning", Database], ["History", "/history", Clock], ["Reports", "/reports", FileText],
  ["Alerts", "/alerts", Bell], ["Settings", "/settings", Settings],
] as const;

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return <div className="shell">
    <aside className="sidebar">
      <Link className="brand" href="/">ANO<span style={{ color: '#7693ff' }}>FIND</span></Link>
      <div className="tagline">DATA OBSERVABILITY PLATFORM</div>
      <div className="nav-label">Application</div>
      {links.map(([name, href, Icon]) => <Link key={href} className={`navlink ${path === href ? 'active' : ''}`} href={href}><Icon size={16} />{name}</Link>)}
    </aside>
    <main className="main">
      <header className="topbar"><div><span className="eyebrow">ANOFIND / </span><span style={{ fontSize: 12 }}>{path === '/' ? 'Overview' : path.slice(1) || 'Overview'}</span></div><span className="badge green">● Local workspace</span></header>
      <div className="content">{children}</div>
    </main>
  </div>;
}
