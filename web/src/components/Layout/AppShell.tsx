import { useEffect, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import styled from 'styled-components';
import { FileSearch } from 'lucide-react';

/** Green brand band on top with the product name, full-height content below. */
const Shell = styled.div`
  display: flex;
  flex-direction: column;
  height: 100vh;
  /* clip, not hidden: a hidden box can still be scrolled by focus or scrollIntoView inside it, and then the
     band slides out of the window; the panes below scroll on their own */
  overflow: hidden;
  overflow: clip;
  background: ${({ theme }) => theme.colors.bg};
`;

const Nav = styled.header`
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: ${({ theme }) => theme.sidebar.bandHeight};
  padding: 10px 18px;
  border-bottom: ${({ theme }) => theme.borders.default};
  background: ${({ theme }) => theme.sidebar.bg};
  color: ${({ theme }) => theme.sidebar.text};
  flex-shrink: 0;
`;

const Brand = styled(Link)`
  display: flex;
  align-items: center;
  gap: 10px;
  color: inherit;
  text-decoration: none;
  font-family: ${({ theme }) => theme.fonts.heading};
  font-size: 20px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: -0.01em;
`;

const Main = styled.main`
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
`;

/** Pages can put their own actions into the band through this slot id. */
export const NAV_SLOT_ID = 'nav-slot';

/**
 * The page itself never scrolls, only its panes do. html, body and #root are clipped with overflow: hidden,
 * which a browser may still scroll on its own (focus of a field near the edge, a search hit); if one of them
 * moved, put it back, or the band is gone and a blank strip shows at the bottom.
 */
function usePinnedPage() {
  useEffect(() => {
    const pin = () => {
      for (const el of [document.scrollingElement, document.body, document.getElementById('root')]) {
        if (el && (el.scrollTop || el.scrollLeft)) el.scrollTo(0, 0);
      }
    };
    window.addEventListener('scroll', pin, true);
    return () => window.removeEventListener('scroll', pin, true);
  }, []);
}

export default function AppShell({ children }: { children: ReactNode }) {
  usePinnedPage();
  return (
    <Shell>
      <Nav>
        <Brand to="/">
          <FileSearch size={22} />
          Alquist Trace
        </Brand>
        <div id={NAV_SLOT_ID} style={{ marginLeft: 'auto', display: 'flex', gap: 8 }} />
      </Nav>
      <Main>{children}</Main>
    </Shell>
  );
}
