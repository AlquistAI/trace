/**
 * Two panes side by side with a divider between them: drag it, or focus it and use the arrow keys.
 * The width of the left pane (percent) is remembered in localStorage under `storageKey`.
 */
import { useCallback, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react';
import styled from 'styled-components';

const MIN = 15;
const MAX = 85;
const STEP = 5;

const Row = styled.div`
  flex: 1;
  min-height: 0;
  display: flex;
`;

const Side = styled.div`
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
`;

/** The 2px line between the panes, with an invisible 10px grab area around it; green while hovered or focused. */
const Divider = styled.div`
  position: relative;
  z-index: 5;
  flex: 0 0 2px;
  cursor: col-resize;
  background: ${({ theme }) => theme.colors.border};
  touch-action: none;

  &::before {
    content: '';
    position: absolute;
    top: 0;
    bottom: 0;
    left: -4px;
    right: -4px;
  }

  &:hover,
  &:focus-visible {
    background: ${({ theme }) => theme.colors.accent};
    outline: none;
  }
`;

const clamp = (n: number) => Math.min(MAX, Math.max(MIN, n));

function remembered(key: string): number {
  const stored = Number(localStorage.getItem(key));
  return stored ? clamp(stored) : 50;
}

export default function SplitPane({ left, right, storageKey }: { left: ReactNode; right: ReactNode; storageKey: string }) {
  const row = useRef<HTMLDivElement>(null);
  const [percent, setPercent] = useState(() => remembered(storageKey));

  const set = useCallback(
    (n: number) => {
      const value = Math.round(clamp(n));
      setPercent(value);
      localStorage.setItem(storageKey, String(value));
    },
    [storageKey],
  );

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'ArrowLeft') set(percent - STEP);
    else if (e.key === 'ArrowRight') set(percent + STEP);
    else return;
    e.preventDefault();
  };

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture?.(e.pointerId);
    const move = (ev: globalThis.PointerEvent) => {
      const box = row.current?.getBoundingClientRect();
      if (box?.width) set(((ev.clientX - box.left) / box.width) * 100);
    };
    const up = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  };

  return (
    <Row ref={row}>
      <Side style={{ flex: `0 0 ${percent}%` }}>{left}</Side>
      <Divider
        role="separator"
        aria-label="Resize the panes"
        aria-orientation="vertical"
        aria-valuemin={MIN}
        aria-valuemax={MAX}
        aria-valuenow={percent}
        tabIndex={0}
        onKeyDown={onKeyDown}
        onPointerDown={onPointerDown}
      />
      <Side style={{ flex: 1 }}>{right}</Side>
    </Row>
  );
}
