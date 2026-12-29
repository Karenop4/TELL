import { useEffect } from "react";
import { createPortal } from "react-dom";

interface GlossaryModalProps {
  readonly onClose: () => void;
}

export function GlossaryModal({ onClose }: GlossaryModalProps) {
  useEffect(() => {
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [onClose]);

  return createPortal(
    <div
      className="modal-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        className="modal-dialog modal-dialog--glossary"
        role="dialog"
        aria-modal="true"
        aria-label="Quick Coach Glossary"
      >
        <div className="evidence-topbar">
          <div className="evidence-topbar__title">
            <span className="category-tag">QUICK GUIDE</span>
            <h2>Coach Glossary — Terms &amp; Symbols</h2>
          </div>
          <button type="button" className="btn-close" onClick={onClose}>
            ✕ Close
          </button>
        </div>

        <div className="glossary-grid">
          <section className="detail-card">
            <h3>Status Badges</h3>
            <dl className="glossary-list">
              <div>
                <dt>
                  <span className="status-badge status-badge--held">✓ Held</span>
                </dt>
                <dd>
                  The habit repeated in later matches above fixed thresholds.{" "}
                  <strong>Actionable for match prep and timeouts.</strong>
                </dd>
              </div>
              <div>
                <dt>
                  <span className="status-badge status-badge--broke">✕ Broke</span>
                </dt>
                <dd>
                  Looked strong earlier, then failed to repeat in later matches.{" "}
                  <strong>Treat as noise and ignore.</strong>
                </dd>
              </div>
              <div>
                <dt>
                  <span className="status-badge status-badge--insufficient">
                    ? Insufficient data
                  </span>
                </dt>
                <dd>
                  Too few rounds in discovery or held-out splits to judge reliably. Wait for more
                  matches.
                </dd>
              </div>
            </dl>
          </section>

          <section className="detail-card">
            <h3>Numbers &amp; Labels</h3>
            <dl className="glossary-list">
              <div>
                <dt>
                  <span className="tell-tag">IF</span> →{" "}
                  <span className="tell-tag tell-tag--expect">CALL</span>
                </dt>
                <dd>
                  <strong>IF</strong> is a round state known at freezetime; <strong>CALL</strong> is
                  the team behavior that follows.
                </dd>
              </div>
              <div>
                <dt>
                  <code>+pp</code> (Lift vs usual)
                </dt>
                <dd>
                  Percentage points above this team&apos;s normal baseline on the same map &amp;
                  side (e.g., 67% vs 40% = <strong>+27 pp</strong>).
                </dd>
              </div>
              <div>
                <dt>
                  <code>k/n</code> &amp; <code>95% CI</code>
                </dt>
                <dd>
                  Exact hits (<code>k</code>) out of opportunities (<code>n</code>) plus a Wilson
                  95% confidence interval showing sample uncertainty.
                </dd>
              </div>
              <div>
                <dt>Discovery vs Held-Out</dt>
                <dd>
                  Matches are split chronologically by date: earliest 60% discover habits; latest
                  40% test whether they still hold.
                </dd>
              </div>
            </dl>
          </section>

          <section className="detail-card">
            <h3>Map &amp; Filter Symbols</h3>
            <dl className="glossary-list">
              <div>
                <dt>
                  <span className="legend-swatch--discovery">●</span> Circle vs{" "}
                  <span className="legend-swatch--heldout">◆</span> Diamond
                </dt>
                <dd>
                  <strong>●</strong> marks earlier Discovery rounds; <strong>◆</strong> marks later
                  Held-Out rounds on the coordinate map.
                </dd>
              </div>
              <div>
                <dt>Cast position only</dt>
                <dd>
                  For early utility, coordinates show where the player stood when casting—
                  <strong>never</strong> where the smoke, flash, or molly landed.
                </dd>
              </div>
              <div>
                <dt>
                  <code>✓</code> on Round State chips
                </dt>
                <dd>
                  Signals a verified (Held) Tell exists for that round condition. Dashed chips have
                  no recorded habit on this map/side and are disabled.
                </dd>
              </div>
              <div>
                <dt>
                  <span className="category-tag">SITE HIT</span>{" "}
                  <span className="category-tag">OPERATOR</span>{" "}
                  <span className="category-tag">EARLY UTILITY</span>{" "}
                  <span className="category-tag">DEFENSE 15S</span>
                </dt>
                <dd>Quick tactical category tags so you can scan calls in under three seconds.</dd>
              </div>
            </dl>
          </section>
        </div>
      </div>
    </div>,
    document.body,
  );
}
