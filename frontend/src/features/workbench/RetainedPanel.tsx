import { memo, useEffect, useState, type ReactNode } from 'react';

// Retain running work and local state without reconciling an invisible tree.
// Returning to the panel always reconciles current props and callback closures.
const Content = memo(function Content({ children }: { active: boolean; children: ReactNode }) {
  return <>{children}</>;
}, (_previous, next) => !next.active);

export function RetainedPanel({ active, children }: { active: boolean; children: ReactNode }) {
  const [opened, setOpened] = useState(active);
  useEffect(() => { if (active) setOpened(true); }, [active]);
  return <div hidden={!active}>{(active || opened) && <Content active={active}>{children}</Content>}</div>;
}
