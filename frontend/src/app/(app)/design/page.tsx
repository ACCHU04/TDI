import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowRight,
  Check,
  Download,
  Layers,
  Palette,
  Plus,
  Sparkles,
  Trash2,
  Type,
} from "lucide-react";

import { PageHeader, SectionHeader } from "@/components/ui/page-header";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import {
  FieldError,
  FieldHint,
  Input,
  Label,
  Textarea,
} from "@/components/ui/input";
import { MetricCard } from "@/components/ui/metric-card";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton, SkeletonText } from "@/components/ui/skeleton";
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/tabs";
import {
  ChartPlaceholder,
  ProvenanceLegend,
  TableSkeleton,
} from "@/components/wireframe";
import { navItems, pageCopy } from "@/content/copy";
import { motionTokens, palette, typeScale } from "@/lib/design-tokens";

export const metadata: Metadata = {
  title: "Design system",
};

export default function DesignPage() {
  return (
    <div className="space-y-10">
      <PageHeader
        eyebrow="Design foundation · M0"
        title="Design system and component gallery"
        description="The visual contract for the TrustDTI rebuild: tokens, type, component states, motion, and page wireframes. Storybook holds the isolated component stories."
        chips={["Light theme only", "WCAG AA target", "Reduced-motion aware"]}
        actions={
          <>
            <Button variant="secondary" asChild>
              <a
                href="http://localhost:6006"
                target="_blank"
                rel="noreferrer"
              >
                <Layers aria-hidden />
                Open Storybook
              </a>
            </Button>
            <Button asChild>
              <Link href="/overview">
                View overview wireframe
                <ArrowRight aria-hidden />
              </Link>
            </Button>
          </>
        }
      />

      <Alert tone="info" title="Review surface, not a final page">
        This route exists for design review. It uses illustrative placeholders
        only. Data wiring starts in M3, after the local API and typed client are
        in place.
      </Alert>

      <section className="space-y-4">
        <SectionHeader
          title="Palette"
          description="Clinical light theme. Semantic colours always travel with a label or shape."
          icon={<Palette />}
        />
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
          {palette.map((colour) => (
            <div
              key={colour.token}
              className="overflow-hidden rounded-md border border-border bg-surface"
            >
              <div
                className="h-16 w-full"
                style={{ backgroundColor: colour.value }}
                aria-hidden
              />
              <div className="p-3">
                <p className="text-sm font-semibold text-ink">{colour.name}</p>
                <p className="mt-0.5 font-mono text-[11px] text-muted">
                  {colour.value}
                </p>
                <p className="mt-1 text-[11px] leading-4 text-muted">
                  {colour.use}
                </p>
              </div>
            </div>
          ))}
        </div>
        <Card className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-semibold text-ink">
              Semantic evidence colours
            </p>
            <p className="mt-0.5 text-xs text-muted">
              Never colour-only. Labels and line styles carry the same meaning.
            </p>
          </div>
          <ProvenanceLegend />
        </Card>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Type scale"
          description="Inter for interface text. Tight tracking on headings, generous line height on body copy."
          icon={<Type />}
        />
        <Card className="divide-y divide-border/70">
          {typeScale.map((type) => (
            <div
              key={type.name}
              className="flex flex-col gap-2 p-4 sm:flex-row sm:items-baseline sm:justify-between"
            >
              <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                  {type.name} · {type.size}px
                </p>
                <p className={`mt-1 text-ink ${type.className}`}>{type.sample}</p>
              </div>
              <code className="shrink-0 rounded bg-[#f4f7fa] px-2 py-1 font-mono text-[11px] text-muted">
                {type.className}
              </code>
            </div>
          ))}
        </Card>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Buttons"
          description="One primary action per region. Icon-only buttons always carry an accessible name."
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">
              Variants
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button>
                <Plus aria-hidden />
                Primary
              </Button>
              <Button variant="secondary">
                <Download aria-hidden />
                Secondary
              </Button>
              <Button variant="outline">Outline</Button>
              <Button variant="ghost">Ghost</Button>
              <Button variant="quiet">Quiet</Button>
              <Button variant="danger">
                <Trash2 aria-hidden />
                Danger
              </Button>
              <Button variant="link">Link</Button>
            </div>
            <p className="mb-3 mt-6 text-xs font-semibold uppercase tracking-wide text-muted">
              Sizes
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button size="sm">Small</Button>
              <Button size="md">Medium</Button>
              <Button size="lg">Large</Button>
              <Button size="icon" aria-label="Add">
                <Plus aria-hidden />
              </Button>
              <Button size="icon-sm" aria-label="Add small">
                <Plus aria-hidden />
              </Button>
            </div>
          </Card>
          <Card className="p-5">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">
              States
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button loading loadingLabel="Scoring">
                Scoring
              </Button>
              <Button variant="secondary" loading>
                Loading
              </Button>
              <Button disabled>Disabled</Button>
              <Button variant="secondary" disabled>
                Disabled secondary
              </Button>
            </div>
            <div className="mt-6 rounded-md border border-border bg-[#f8fbfd] p-4">
              <p className="text-sm font-semibold text-ink">Interaction rules</p>
              <ul className="mt-2 space-y-1.5 text-xs leading-5 text-muted">
                <li>· Hover: colour and border shift only.</li>
                <li>· Active: 2% press scale, 120ms.</li>
                <li>· Focus: visible 2px ring with offset.</li>
                <li>· Loading: spinner plus a text label, never spinner alone.</li>
              </ul>
            </div>
          </Card>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Badges and status"
          description="Every badge combines tone, dot, and text. Status is never colour-only."
        />
        <Card className="p-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="neutral" dot>
              Neutral
            </Badge>
            <Badge tone="blue" dot>
              Curated
            </Badge>
            <Badge tone="teal" dot>
              Measured
            </Badge>
            <Badge tone="amber" dot>
              Uncertain
            </Badge>
            <Badge tone="red" dot>
              Negative
            </Badge>
            <Badge tone="purple" dot>
              Predicted
            </Badge>
            <Badge tone="ink" dot>
              Ink
            </Badge>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <Badge size="sm">Small</Badge>
            <Badge size="md">Medium</Badge>
            <Badge size="lg">Large</Badge>
          </div>
        </Card>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Cards and metrics"
          description="Cards carry one idea. Metrics use tabular numerals so values align across rows."
        />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            label="Measured links"
            value="—"
            note="Direct observations"
            tone="teal"
            trend={{ direction: "flat", label: "No change" }}
          />
          <MetricCard
            label="Curated links"
            value="—"
            note="Knowledge base"
            tone="blue"
            trend={{ direction: "up", label: "Source-linked" }}
          />
          <MetricCard
            label="Predicted links"
            value="—"
            note="Model output"
            tone="purple"
            trend={{ direction: "down", label: "Uncertain" }}
          />
          <MetricCard
            label="Uncertain pairs"
            value="—"
            note="Conformal set"
            tone="amber"
          />
        </div>
        <div className="grid gap-3 lg:grid-cols-3">
          <Card className="p-5">
            <CardHeader className="p-0">
              <CardTitle>Default card</CardTitle>
              <CardDescription>
                Border, surface, and soft elevation for dense evidence views.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0 pt-4">
              <p className="text-sm leading-6 text-muted">
                Use for summaries, forms, and table containers.
              </p>
            </CardContent>
            <CardFooter className="mt-4 px-0 pb-0">
              <Button variant="secondary" size="sm">
                Action
              </Button>
            </CardFooter>
          </Card>
          <Card variant="interactive" className="p-5">
            <CardHeader className="p-0">
              <CardTitle>Interactive card</CardTitle>
              <CardDescription>
                Hover lift is 2px and respects reduced motion.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0 pt-4">
              <p className="text-sm leading-6 text-muted">
                Use for navigation and drill-down targets, never for static
                content.
              </p>
            </CardContent>
          </Card>
          <Card variant="quiet" className="p-5">
            <CardHeader className="p-0">
              <CardTitle>Quiet card</CardTitle>
              <CardDescription>
                Nested surface with no shadow for secondary detail.
              </CardDescription>
            </CardHeader>
            <CardContent className="p-0 pt-4">
              <p className="text-sm leading-6 text-muted">
                Use inside a card or alongside a primary panel.
              </p>
            </CardContent>
          </Card>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Form controls"
          description="Labels are always visible. Hints explain context; errors explain the fix."
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="space-y-4 p-5">
            <div className="space-y-1.5">
              <Label htmlFor="design-name">Compound name</Label>
              <Input id="design-name" placeholder="Search a compound" />
              <FieldHint>Use the name or identifier from the local release.</FieldHint>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="design-select">Evidence type</Label>
              <Select defaultValue="all">
                <SelectTrigger id="design-select">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All evidence</SelectItem>
                  <SelectItem value="measured">Measured</SelectItem>
                  <SelectItem value="curated">Curated</SelectItem>
                  <SelectItem value="predicted">Predicted</SelectItem>
                </SelectContent>
              </Select>
              <FieldHint>Filtering never changes the underlying evidence.</FieldHint>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="design-error">Disease name</Label>
              <Input
                id="design-error"
                defaultValue="Ambiguous entry"
                aria-invalid
                aria-describedby="design-error-hint"
              />
              <FieldError id="design-error-hint">
                Choose one disease from the list to continue.
              </FieldError>
            </div>
          </Card>
          <Card className="space-y-4 p-5">
            <div className="space-y-1.5">
              <Label htmlFor="design-notes">Review note</Label>
              <Textarea
                id="design-notes"
                placeholder="Optional note for a human reviewer"
              />
              <FieldHint>
                Notes stay local and are not sent to a model in this preview.
              </FieldHint>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="design-disabled">Disabled input</Label>
              <Input id="design-disabled" value="Connected in M3" disabled readOnly />
              <FieldHint>Disabled controls explain why they are unavailable.</FieldHint>
            </div>
          </Card>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Tabs, alerts, and states"
          description="Tabs change the view, not the data. Alerts state what happened and what to do."
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5">
            <Tabs defaultValue="overview">
              <TabsList>
                <TabsTrigger value="overview">Overview</TabsTrigger>
                <TabsTrigger value="evidence">Evidence</TabsTrigger>
                <TabsTrigger value="provenance">Provenance</TabsTrigger>
              </TabsList>
              <TabsContent value="overview">
                <div className="rounded-md border border-border bg-[#fbfdfe] p-4 text-sm leading-6 text-muted">
                  Overview content. Tabs are keyboard accessible and announce the
                  active panel.
                </div>
              </TabsContent>
              <TabsContent value="evidence">
                <div className="rounded-md border border-border bg-[#fbfdfe] p-4 text-sm leading-6 text-muted">
                  Evidence content. Measured, curated, and predicted stay separate.
                </div>
              </TabsContent>
              <TabsContent value="provenance">
                <div className="rounded-md border border-border bg-[#fbfdfe] p-4 text-sm leading-6 text-muted">
                  Provenance content. Source, split, and run identifiers.
                </div>
              </TabsContent>
            </Tabs>
          </Card>
          <div className="space-y-3">
            <Alert tone="info" title="Information">
              A neutral explanation or a next step.
            </Alert>
            <Alert tone="success" title="Loaded">
              The local service responded. Data is current.
            </Alert>
            <Alert tone="warning" title="Pilot evidence">
              One run per split. Not a final report result.
            </Alert>
            <Alert tone="danger" title="Service unavailable">
              The local API did not respond. Retry after starting the service.
            </Alert>
          </div>
        </div>
        <div className="grid gap-3 lg:grid-cols-3">
          <Card className="p-5">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">
              Loading skeleton
            </p>
            <SkeletonText lines={4} />
          </Card>
          <Card className="p-5">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">
              Empty state
            </p>
            <EmptyState
              title="No score yet"
              body="Select a pair to see the result contract."
              icon={Sparkles}
            />
          </Card>
          <Card className="p-5">
            <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">
              Inline loading
            </p>
            <div className="flex items-center gap-3">
              <Skeleton className="size-10 rounded-full" />
              <div className="flex-1 space-y-2">
                <Skeleton className="h-3 w-1/2" />
                <Skeleton className="h-3 w-3/4" />
                <Skeleton className="h-3 w-1/3" />
              </div>
            </div>
          </Card>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Data placeholders"
          description="Every placeholder is labelled. No chart or table pretends to be live."
        />
        <div className="grid gap-4 lg:grid-cols-2">
          <ChartPlaceholder
            title="Evidence by provenance"
            description="Line chart placeholder with a labelled illustrative state."
            variant="line"
          />
          <TableSkeleton
            title="Evidence table"
            description="Column and row structure before data is wired."
            rows={5}
            columns={4}
          />
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Motion"
          description="Transform and opacity only. Nothing longer than 700ms. Reduced motion collapses all durations."
        />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {motionTokens.map((token) => (
            <Card key={token.name} className="p-4">
              <p className="text-sm font-semibold text-ink">{token.name}</p>
              <p className="mt-1 font-mono text-xs text-blue">{token.duration}ms</p>
              <p className="mt-1 text-[11px] leading-5 text-muted">{token.use}</p>
            </Card>
          ))}
        </div>
        <div className="grid gap-3 lg:grid-cols-3">
          <Card variant="interactive" className="p-5">
            <p className="text-sm font-semibold text-ink">Hover lift</p>
            <p className="mt-1 text-sm leading-6 text-muted">
              Hover this card. The lift is 2px with a soft shadow.
            </p>
            <span className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue">
              <Check className="size-3" aria-hidden />
              180ms · transform + shadow
            </span>
          </Card>
          <Card className="p-5 animate-fade-up">
            <p className="text-sm font-semibold text-ink">Fade up</p>
            <p className="mt-1 text-sm leading-6 text-muted">
              Page sections enter once on mount. No repeating motion.
            </p>
            <span className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue">
              <Check className="size-3" aria-hidden />
              320ms · opacity + transform
            </span>
          </Card>
          <Card className="p-5">
            <p className="text-sm font-semibold text-ink">Shimmer</p>
            <p className="mt-1 text-sm leading-6 text-muted">
              Loading skeletons use a subtle shimmer, disabled under reduced motion.
            </p>
            <Skeleton className="mt-3 h-2.5 w-full" />
          </Card>
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Page wireframes"
          description="Seven pages, one shell. Each route uses the same navigation and boundary panel."
        />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {navItems.map((item) => {
            const copy = pageCopy[item.href.slice(1) as keyof typeof pageCopy];
            return (
              <Card key={item.href} variant="interactive" className="p-5">
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-ink">{item.label}</p>
                  <Badge tone="neutral" size="sm">
                    Wireframe
                  </Badge>
                </div>
                <p className="mt-1.5 text-sm leading-6 text-muted">
                  {copy?.description ?? item.description}
                </p>
                <Link
                  href={item.href}
                  className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-blue hover:underline"
                >
                  Open page
                  <ArrowRight className="size-3" aria-hidden />
                </Link>
              </Card>
            );
          })}
        </div>
      </section>

      <section className="space-y-4">
        <SectionHeader
          title="Accessibility notes"
          description="The target is WCAG 2.2 AA, keyboard-first core journeys, and a grade 8–10 reading level."
        />
        <div className="grid gap-3 md:grid-cols-2">
          {[
            {
              title: "Colour is never alone",
              body: "Every semantic colour is paired with text, a dot, a line style, or a shape.",
            },
            {
              title: "Focus is visible",
              body: "A 2px blue ring with offset appears on every interactive element.",
            },
            {
              title: "Motion is optional",
              body: "prefers-reduced-motion collapses animation and transition durations.",
            },
            {
              title: "Errors explain the fix",
              body: "Validation messages say what to change, not just that something failed.",
            },
            {
              title: "Reading level",
              body: "Copy favours short sentences and plain terms. Glossary entries cover jargon.",
            },
            {
              title: "Keyboard journeys",
              body: "Navigation, filters, tabs, dialogs, and forms are reachable without a pointer.",
            },
          ].map((item) => (
            <Card key={item.title} className="flex gap-3 p-4">
              <Check className="mt-0.5 size-4 shrink-0 text-teal" aria-hidden />
              <div>
                <p className="text-sm font-semibold text-ink">{item.title}</p>
                <p className="mt-1 text-sm leading-6 text-muted">{item.body}</p>
              </div>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
