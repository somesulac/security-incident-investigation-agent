import { createContext, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';

const NamePhase = createContext(false);

/** One clock keeps every visible wordmark in sync, including message authors. */
export function AssistantNameProvider({ children }: { children: ReactNode }) {
  const [swapped, setSwapped] = useState(false);
  useEffect(() => {
    const timer = window.setInterval(() => setSwapped(value => !value), 3000);
    return () => window.clearInterval(timer);
  }, []);
  return <NamePhase.Provider value={swapped}>{children}</NamePhase.Provider>;
}

/** Real text alternates even when the OS disables decorative motion. */
export default function AssistantName() {
  const swapped = useContext(NamePhase);
  return <span className="assistant-name" role="img" aria-label="SIIA">
    <span aria-hidden="true">SI</span>
    <span className="assistant-name-suffix" aria-hidden="true"><span key={swapped ? 'AI' : 'IA'} className="assistant-name-face">{swapped ? 'AI' : 'IA'}</span></span>
  </span>;
}
