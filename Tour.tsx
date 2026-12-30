import React, { createContext, useContext, useEffect, useRef } from "react";
import { ArrowLeft, ArrowRight, X } from "lucide-react";

export const TourMode = createContext(false);
export const steps = [
  [
    "Calculator",
    "Find the best card",
    "Change Dining to Gas and watch the ranking shift. Open any result to see the math.",
  ],
  [
    "My wallet",
    "Look inside a card",
    "Browse 30 cards and check the issuer rules. Try searching for Savor or adjusting a point valuation.",
  ],
  [
    "Simulator",
    "Replay a year of spending",
    "Compare one card with choosing the best card for every purchase. Edit a row and run the simulation again.",
  ],
  [
    "Portfolio",
    "Choose a smaller wallet",
    "The optimizer accounts for fees, credits and spending caps. Lower the card limit and compare annual net value.",
  ],
  [
    "Insights",
    "Find missed rewards",
    "Compare the cards used with the suggested allocation. Open the purchase breakdown to see which choices mattered.",
  ],
  [
    "Statements",
    "Catch a rewards mismatch",
    "Look for Takeout in the synthetic statement. Compare recorded points with expected earnings and try a rounding method.",
  ],
  [
    "Travel",
    "Compare transfer partners",
    "Compare a direct redemption with partner transfers. Switch between Chase and Bilt, then compare redemptions again.",
  ],
] as const;

// Start each real workflow once, after its initial inputs have arrived.
export function useSample(run: () => void, ready = true) {
  const touring = useContext(TourMode);
  const started = useRef(false);
  useEffect(() => {
    if (touring && ready && !started.current) {
      started.current = true;
      run();
    }
  }, [touring, ready, run]);
  return touring;
}

export function Guide({
  tab,
  go,
  finish,
}: {
  tab: string;
  go: (tab: string) => void;
  finish: () => void;
}) {
  const i = steps.findIndex(([name]) => name === tab);
  const last = i === steps.length - 1;
  const region = useRef<HTMLDivElement>(null);
  useEffect(() => {
    region.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !document.querySelector("dialog[open]"))
        finish();
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [tab, finish]);
  return (
    <div
      ref={region}
      className="guide"
      role="region"
      aria-label="Guided tour"
      tabIndex={-1}
    >
      <div className="guide-copy" aria-live="polite" aria-atomic="true">
        <div className="guide-step">
          Sample tour · {i + 1} of {steps.length}
        </div>
        <b>{steps[i][1]}</b>
        <p>{steps[i][2]}</p>
      </div>
      <div className="guide-actions">
        <button disabled={!i} onClick={() => go(steps[i - 1][0])}>
          <ArrowLeft />
          Back
        </button>
        <button
          className="primary"
          onClick={() => (last ? finish() : go(steps[i + 1][0]))}
        >
          {last ? "Finish tour" : "Next"}
          <ArrowRight />
        </button>
        <button aria-label="Exit tour" title="Exit tour (Esc)" onClick={finish}>
          <X />
        </button>
      </div>
      <div
        className="guide-progress"
        aria-hidden="true"
        style={{ width: (100 * (i + 1)) / steps.length + "%" }}
      />
    </div>
  );
}
