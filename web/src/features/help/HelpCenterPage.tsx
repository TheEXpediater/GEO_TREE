import { BookOpen, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useLocation } from "react-router-dom";

import { Button } from "@/components/ui/Button";
import { Card, PageHeader } from "@/components/ui/Display";

import { PAGE_GUIDES, getPageGuide } from "./helpContent";
import { GuideSections } from "./HelpOverlays";
import { useHelp } from "./HelpProvider";
import { useAuth } from "@/auth/AuthContext";

export function HelpCenterPage() {
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { startTour } = useHelp();
  const { user } = useAuth();
  const location = useLocation();
  const current = getPageGuide(location, user?.role);
  const availableGuides = PAGE_GUIDES.filter((guide) => !guide.superAdminOnly || user?.role === "SUPER_ADMIN");
  const selected = availableGuides.find((guide) => guide.id === selectedId);
  const visible = useMemo(() => {
    const value = query.trim().toLocaleLowerCase();
    if (!value) return availableGuides;
    return availableGuides.filter((guide) => `${guide.title} ${guide.purpose} ${guide.actions} ${guide.keywords}`.toLocaleLowerCase().includes(value));
  }, [query, user?.role]);

  return (
    <div className="space-y-6" data-tour="help-center">
      <PageHeader eyebrow="Help and guidance" title="Help Center" description="Find a short guide for the part of VANE you are using." />
      <Card className="grid items-center gap-5 p-5 sm:grid-cols-[1fr_auto]">
        <div className="flex items-start gap-4"><img src="/help/illustrations/17-help-center.png" alt="" className="hidden h-20 w-24 shrink-0 object-contain sm:block" /><div><h2 className="text-lg font-semibold">Getting started</h2><p className="mt-1 max-w-3xl text-sm text-ink-muted">Use the introduction for a quick tour of the main workspace. Page guides explain the controls and reminders for one area at a time. Your onboarding preference stays in this browser for this account.</p><p className="mt-2 text-sm text-ink-muted">Current page: <span className="font-medium text-ink">{current.title}</span></p><Button className="mt-3" size="sm" onClick={() => setSelectedId(current.id)}>Open this page guide</Button></div></div>
        <Button variant="primary" onClick={startTour}>Start / Replay Introduction</Button>
      </Card>
      <div className="grid gap-5 lg:grid-cols-[minmax(16rem,0.8fr)_minmax(0,1.2fr)]">
        <Card className="overflow-hidden">
          <div className="border-b border-line p-4"><label className="sr-only" htmlFor="help-search">Search help guides</label><div className="relative"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" aria-hidden /><input id="help-search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search guides" className="h-10 w-full rounded-lg border border-line-strong bg-surface pl-9 pr-3 text-sm outline-none focus:border-moss focus:ring-2 focus:ring-moss/20" /></div></div>
          <div className="max-h-[65vh] overflow-y-auto p-2" aria-label="Page guides">{visible.length ? visible.map((guide) => <button key={guide.id} type="button" onClick={() => setSelectedId(guide.id)} aria-pressed={selectedId === guide.id} className={`flex w-full items-start gap-3 rounded-lg px-3 py-3 text-left hover:bg-cream ${selectedId === guide.id ? "bg-moss-soft" : ""}`}><BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-forest" aria-hidden /><span><span className="block text-sm font-medium">{guide.title}</span><span className="mt-0.5 block text-xs text-ink-muted">{guide.purpose}</span></span></button>) : <p className="p-4 text-sm text-ink-muted">No guides match that search.</p>}</div>
        </Card>
        <Card className="min-w-0 p-5">{selected ? <div className="space-y-5"><div className="flex items-start justify-between gap-3"><div><p className="text-2xs font-semibold uppercase tracking-[0.14em] text-clay">Page guide</p><h2 className="mt-1 text-xl font-semibold">{selected.title}</h2></div><Button size="sm" onClick={() => setSelectedId(null)}>Close guide</Button></div><img src={`/help/illustrations/${selected.illustration}`} alt={selected.alt} className="mx-auto max-h-48 w-full rounded-xl object-contain" /><GuideSections guide={selected} /></div> : <div className="flex min-h-64 flex-col items-center justify-center text-center"><img src={`/help/illustrations/${current.illustration}`} alt="" className="mb-3 max-h-40 w-full object-contain" /><h2 className="text-lg font-semibold">Choose a page guide</h2><p className="mt-1 max-w-sm text-sm text-ink-muted">Select a guide from the list. Use the question-mark button in the page header for help that matches the page you are viewing.</p></div>}</Card>
      </div>
      <p className="text-xs text-ink-faint">Help and onboarding preferences are stored in this browser and do not automatically sync between devices.</p>
    </div>
  );
}
