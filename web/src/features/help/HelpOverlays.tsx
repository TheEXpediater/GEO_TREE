import { ArrowLeft, ArrowRight, CircleHelp, ExternalLink, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { Button, IconButton } from "@/components/ui/Button";
import { Dialog, Drawer } from "@/components/ui/Overlay";

import { getPageGuide, TOUR_STEPS } from "./helpContent";
import { useHelp } from "./HelpProvider";

export function ContextualHelp() {
  const { pathname, search } = useLocation();
  const guide = getPageGuide({ pathname, search });
  const { guideOpen, openGuide, closeGuide, startTour } = useHelp();
  return (
    <>
      <button type="button" onClick={openGuide} aria-label={`Help for ${guide.title}`} title={`Help for ${guide.title}`} className="flex h-9 w-9 items-center justify-center rounded-full border border-line-strong bg-surface text-forest shadow-card hover:bg-moss-soft focus-visible:outline-moss">
        <CircleHelp className="h-[18px] w-[18px]" aria-hidden />
        <span className="sr-only">Help</span>
      </button>
      <Drawer open={guideOpen} onClose={closeGuide} title={guide.title} subtitle="Page guide" footer={
        <>
          <Link to="/help" onClick={closeGuide} className="inline-flex h-10 shrink-0 items-center justify-center whitespace-nowrap rounded-lg border border-line-strong bg-surface px-4 text-sm font-medium text-ink shadow-card hover:bg-sand/70">Open Help Center <ExternalLink className="ml-1 h-3.5 w-3.5" aria-hidden /></Link>
          <Button variant="primary" onClick={startTour}>Start / Replay Guided Tour</Button>
        </>
      }>
        <GuideBody guide={guide} />
      </Drawer>
    </>
  );
}

export function GuideBody({ guide }: { guide: ReturnType<typeof getPageGuide> }) {
  return (
    <div className="space-y-5">
      <img src={`/help/illustrations/${guide.illustration}`} alt={guide.alt} className="mx-auto max-h-48 w-full rounded-xl object-contain" />
      <GuideSections guide={guide} />
    </div>
  );
}

export function GuideSections({ guide }: { guide: ReturnType<typeof getPageGuide> }) {
  return (
    <div className="space-y-4 text-sm">
      <section><h3 className="font-semibold">What is this page for?</h3><p className="mt-1 text-ink-muted">{guide.purpose}</p></section>
      <section><h3 className="font-semibold">What can you do here?</h3><p className="mt-1 text-ink-muted">{guide.actions}</p></section>
      <section><h3 className="font-semibold">How to use the main features</h3><ol className="mt-1 list-decimal space-y-1 pl-5 text-ink-muted">{guide.steps.map((step) => <li key={step}>{step}</li>)}</ol></section>
      <section className="rounded-lg bg-amber-soft p-3"><h3 className="font-semibold">Important reminders</h3><p className="mt-1 text-ink-muted">{guide.reminders}</p></section>
    </div>
  );
}

export function WelcomeModal() {
  const { welcomeOpen, closeWelcome, startTour } = useHelp();
  const [hide, setHide] = useState(false);
  function dismiss(choice: "explored" | "skip" | "hidden") {
    closeWelcome(hide ? "hidden" : choice);
  }
  return (
    <Dialog open={welcomeOpen} onClose={() => dismiss("skip")} size="lg" title="Welcome to VANE Admin!" description="Your central workspace for managing tamarind tree records, field information, leaf assessments, and application users." footer={
      <div className="flex w-full flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-between">
        <label className="flex items-center gap-2 text-sm text-ink-muted"><input type="checkbox" checked={hide} onChange={(event) => setHide(event.target.checked)} className="h-4 w-4 rounded border-line-strong accent-forest" /> Don't show this again</label>
        <div className="flex flex-wrap justify-end gap-2"><Button onClick={() => dismiss("skip")}>Skip for Now</Button><Button onClick={() => dismiss("explored")}>Explore on My Own</Button><Button variant="primary" onClick={() => { if (hide) closeWelcome("hidden"); startTour(); }}>Start Guided Tour</Button></div>
      </div>
    }>
      <div className="grid items-center gap-5 sm:grid-cols-[1fr_1fr]">
        <img src="/help/illustrations/00-welcome.png" alt="Illustration welcoming administrators to VANE" className="mx-auto max-h-56 w-full object-contain" />
        <div className="space-y-2 text-sm text-ink-muted"><p>Use the short introduction to find the main areas of your workspace.</p><p>Your onboarding choice is saved in this browser for this account. It does not automatically sync to another device.</p></div>
      </div>
    </Dialog>
  );
}

export function HelpOverlays({ tourIndex, setTourIndex }: { tourIndex: number; setTourIndex: (index: number) => void; locationKey: string }) {
  const { tourActive, finishTour, stopTour } = useHelp();
  return <><WelcomeModal />{tourActive ? <GuidedTour index={tourIndex} setIndex={setTourIndex} onFinish={finishTour} onSkip={stopTour} /> : null}</>;
}

function GuidedTour({ index, setIndex, onFinish, onSkip }: { index: number; setIndex: (index: number) => void; onFinish: () => void; onSkip: () => void }) {
  const navigate = useNavigate();
  const location = useLocation();
  const step = TOUR_STEPS[index];
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [missing, setMissing] = useState(false);
  const panelRef = useRef<HTMLElement>(null);
  const locationKey = `${location.pathname}${location.search}`;

  useEffect(() => {
    if (!step) return;
    setRect(null);
    setMissing(false);
    const expected = new URL(step.route, window.location.origin);
    if (location.pathname !== expected.pathname || location.search !== expected.search) {
      navigate(step.route);
      return;
    }
    let elapsed = 0;
    const timer = window.setInterval(() => {
      const target = document.querySelector<HTMLElement>(`[data-tour="${step.target}"]`);
      if (target) {
        setRect(target.getBoundingClientRect());
        window.clearInterval(timer);
      } else if ((elapsed += 100) >= 2200) {
        setMissing(true);
        window.clearInterval(timer);
      }
    }, 100);
    const resize = () => {
      const target = document.querySelector<HTMLElement>(`[data-tour="${step.target}"]`);
      if (target) setRect(target.getBoundingClientRect());
    };
    window.addEventListener("resize", resize);
    window.addEventListener("scroll", resize, true);
    return () => { window.clearInterval(timer); window.removeEventListener("resize", resize); window.removeEventListener("scroll", resize, true); };
  }, [index, locationKey, navigate, location.pathname, location.search, step]);

  useEffect(() => { panelRef.current?.focus({ preventScroll: true }); }, [index]);

  useEffect(() => {
    const keydown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onSkip();
      if (event.key === "ArrowRight") advance();
      if (event.key === "ArrowLeft" && index > 0) setIndex(index - 1);
    };
    window.addEventListener("keydown", keydown);
    return () => window.removeEventListener("keydown", keydown);
  }, [index, onSkip, setIndex]);

  function advance() { if (index === TOUR_STEPS.length - 1) onFinish(); else setIndex(index + 1); }
  if (!step) return null;
  return (
    <div className="fixed inset-0 z-[60] pointer-events-none" aria-live="polite">
      {rect ? <div aria-hidden className="fixed rounded-lg border-[3px] border-[#C9A35B] shadow-[0_0_0_9999px_rgba(20,41,29,0.45)] transition-none" style={{ left: Math.max(4, rect.left - 5), top: Math.max(4, rect.top - 5), width: rect.width + 10, height: rect.height + 10 }} /> : <div aria-hidden className="absolute inset-0 bg-forest-deep/45" />}
      <section ref={panelRef} tabIndex={-1} role="dialog" aria-modal="false" aria-label={`Guided tour: ${step.title}`} className="pointer-events-auto fixed bottom-4 left-4 right-4 max-w-md rounded-xl border border-line bg-surface p-4 shadow-raised focus:outline-none sm:bottom-6 sm:left-auto sm:right-6">
        <div className="flex items-start justify-between gap-3"><div><p className="text-xs font-semibold uppercase tracking-wide text-clay">Step {index + 1} of {TOUR_STEPS.length}</p><h2 className="mt-1 text-lg font-semibold">{step.title}</h2></div><IconButton icon={X} label="Close tour" size="sm" onClick={onSkip} /></div>
        <p className="mt-2 text-sm text-ink-muted">{missing ? `This page element is not available right now. You can continue safely or go back.` : step.body}</p>
        <div className="mt-4 flex items-center justify-between gap-2"><button type="button" onClick={onSkip} className="rounded px-2 py-1 text-sm text-ink-muted underline">Skip Tour</button><div className="flex gap-2"><Button size="sm" icon={ArrowLeft} disabled={index === 0} onClick={() => setIndex(index - 1)}>Previous</Button><Button size="sm" variant="primary" icon={ArrowRight} onClick={advance}>{index === TOUR_STEPS.length - 1 ? "Finish" : "Next"}</Button></div></div>
      </section>
    </div>
  );
}
