"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Dna,
  Gauge,
  Info,
  Layers,
  MinusCircle,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Target,
  type LucideIcon,
} from "lucide-react";

import { ApiErrorState, ApiLoadingState } from "@/components/api-states";
import { HelpTip } from "@/components/help-tip";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FieldHint, Label, Textarea } from "@/components/ui/input";
import { MetricCard } from "@/components/ui/metric-card";
import { PageHeader, SectionHeader } from "@/components/ui/page-header";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { contextHelp, pageCopy } from "@/content/copy";
import type {
  ApiMeta,
  CandidateListData,
  FusionMetricsData,
  FusionScoreData,
  FusionStatusData,
} from "@/lib/api/client";
import { candidateStateLabel, candidateStateTone } from "../candidates/candidates-format";

import {
  candidateDisplayLabel,
  candidateLongLabel,
  conformalOutcome,
  formatCount,
  formatFour,
  formatProbability,
  formatTimestamp,
  fusionTestSummary,
  recordedCandidateAgrees,
  scoreResultLabel,
  scoringInputReady,
  scoringSplitLabel,
  scoringVariants,
  type Candidate,
  type ScoringMode,
} from "./scoring-format";

export type ScoreEnvelope = {
  data: FusionScoreData;
  meta: ApiMeta;
  warnings?: string[];
};

export type ScoringResult = {
  key: string;
  envelope: ScoreEnvelope;
};

export function ScoringHeader({ available, liveEnabled = true }: { available?: boolean; liveEnabled?: boolean }) {
  const copy = pageCopy.scoring;

  return (
    <PageHeader
      eyebrow={copy.eyebrow}
      title={copy.title}
      description={copy.description}
      chips={[...copy.chips]}
      actions={
        <>
          <Badge tone={available === false ? "red" : "teal"} dot>
            {available === false
              ? "Unavailable"
              : liveEnabled
                ? "Local scorer"
                : "Precomputed"}
          </Badge>
          <Button variant="secondary" asChild>
            <Link href="/models">
              <ShieldCheck aria-hidden />
              Model evidence
            </Link>
          </Button>
          <Button variant="ghost" asChild>
            <Link href="/about">
              <BookOpen aria-hidden />
              Boundaries
            </Link>
          </Button>
        </>
      }
    />
  );
}

export function ScoringView({
  status,
  metrics,
  metricsPending,
  metricsError,
  onRetryMetrics,
  split,
  onSplitChange,
  variant = "reproduction",
  onVariantChange,
  mode,
  onModeChange,
  candidateId,
  onCandidateChange,
  candidates,
  candidatesPending,
  candidatesError,
  onRetryCandidates,
  selectedCandidate,
  smiles,
  sequence,
  onSmilesChange,
  onSequenceChange,
  onScore,
  isScoring,
  scoreError,
  result,
  resultLabel,
  liveEnabled = true,
}: {
  status: FusionStatusData;
  metrics?: FusionMetricsData;
  metricsPending: boolean;
  metricsError?: unknown;
  onRetryMetrics: () => void;
  split: string;
  onSplitChange: (value: string) => void;
  variant?: string;
  onVariantChange?: (value: string) => void;
  mode: ScoringMode;
  onModeChange: (value: ScoringMode) => void;
  candidateId?: string;
  onCandidateChange: (value: string) => void;
  candidates?: CandidateListData;
  candidatesPending: boolean;
  candidatesError?: unknown;
  onRetryCandidates: () => void;
  selectedCandidate?: Candidate;
  smiles: string;
  sequence: string;
  onSmilesChange: (value: string) => void;
  onSequenceChange: (value: string) => void;
  onScore: () => void;
  isScoring: boolean;
  scoreError?: unknown;
  result?: ScoringResult;
  resultLabel?: string;
  liveEnabled?: boolean;
}) {
  if (!status.available) {
    return <ScoringUnavailable status={status} />;
  }

  const summary = fusionTestSummary(metrics);
  const metricsUnavailable = Boolean(metricsError);
  const ready = scoringInputReady({
    mode,
    split,
    candidateId: selectedCandidate?.candidate_id,
    smiles,
    sequence,
  });

  return (
    <div className="space-y-8">
      <ScoringHeader available={status.available} liveEnabled={liveEnabled} />

      <Alert
        tone="warning"
        title={
          liveEnabled
            ? "Locally retrained model, not the original research checkpoint"
            : "Precomputed review set"
        }
        icon={ShieldAlert}
        action={
          <Badge tone="amber" dot>
            {liveEnabled ? "Live scoring" : "Precomputed"}
          </Badge>
        }
      >
        {liveEnabled ? (
          <>
            <p>
              Scores come from the locally retrained Fusion V1 model identified
              as <span className="font-mono text-xs">{status.model_id ?? "unknown"}</span>.
              The original research checkpoints are not in this checkout.
            </p>
            <p className="mt-1 text-xs">
              Treat the output as triage evidence, not a verdict, a label, or a
              clinical recommendation.
            </p>
          </>
        ) : (
          <p>
            This public build shows stored candidate predictions and recorded
            test metrics. Live pair scoring runs in the local build only.
          </p>
        )}
      </Alert>

      <section aria-labelledby="scoring-metrics-title" className="space-y-3">
        <SectionHeader
          id="scoring-metrics-title"
          title="Recorded test metrics"
          description={
            variant === "full"
              ? "Full-dataset local test metrics for the selected split. Not the original research checkpoint."
              : "Recorded metrics for the selected split. These are row-capped pilot results, not external validation."
          }
          actions={
            <>
              <HelpTip
                term={contextHelp.mondrianConformal.term}
                definition={contextHelp.mondrianConformal.definition}
              />
              <Badge tone={metricsUnavailable ? "amber" : "purple"} dot>
                {metricsUnavailable
                  ? "Metrics unavailable"
                  : variant === "full"
                    ? "Full dataset"
                    : "Locally retrained"}
              </Badge>
            </>
          }
        />
        {metricsUnavailable ? (
          <Alert
            tone="neutral"
            title="Metrics unavailable"
            action={
              <Button variant="secondary" size="sm" onClick={onRetryMetrics}>
                Try again
              </Button>
            }
          >
            The scoring endpoint did not
            return test metrics for this split.
          </Alert>
        ) : null}
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard
            label={`${scoringSplitLabel(split)} test ROC-AUC`}
            value={
              metricsPending
                ? "Loading"
                : metricsUnavailable
                  ? "Unavailable"
                  : formatFour(summary.rocAuc)
            }
            note={
              variant === "full"
                ? "Full-dataset local test split"
                : "Local row-capped test split"
            }
            icon={Gauge}
            tone="purple"
          />
          <MetricCard
            label="Average precision"
            value={
              metricsPending
                ? "Loading"
                : metricsUnavailable
                  ? "Unavailable"
                  : formatFour(summary.averagePrecision)
            }
            note="Active-class ranking"
            icon={Target}
            tone="blue"
          />
          <MetricCard
            label="Mondrian coverage"
            value={
              metricsPending
                ? "Loading"
                : metricsUnavailable
                  ? "Unavailable"
                  : `${summary.mondrianCoveragePercent?.toFixed(1) ?? "-"}%`
            }
            note={`Nominal 90% at alpha ${status.alpha?.toFixed(2) ?? "0.10"}`}
            icon={ShieldCheck}
            tone="teal"
          />
          <MetricCard
            label="Empty sets"
            value={
              metricsPending
                ? "Loading"
                : metricsUnavailable
                  ? "Unavailable"
                  : formatCount(summary.emptySetCount)
            }
            note={`${formatCount(summary.nTest)} test rows`}
            icon={Layers}
            tone="amber"
          />
        </div>
        <p className="text-xs leading-5 text-muted">
          Model:{" "}
          <span className="font-mono">
            {summary.modelId ?? status.model_id ?? "not reported"}
          </span>
          . Coverage is empirical on the pilot sample, not a formal guarantee.
        </p>
      </section>

      {liveEnabled ? (
        <div className="grid gap-4 xl:grid-cols-12">
          <PairFormCard
            split={split}
            onSplitChange={onSplitChange}
            variant={variant}
            onVariantChange={onVariantChange}
            mode={mode}
            onModeChange={onModeChange}
            candidateId={candidateId}
            onCandidateChange={onCandidateChange}
            candidates={candidates}
            candidatesPending={candidatesPending}
            candidatesError={candidatesError}
            onRetryCandidates={onRetryCandidates}
            selectedCandidate={selectedCandidate}
            smiles={smiles}
            sequence={sequence}
            onSmilesChange={onSmilesChange}
            onSequenceChange={onSequenceChange}
            onScore={onScore}
            isScoring={isScoring}
            ready={ready}
          />

          <ResultCard
            result={result}
            resultLabel={resultLabel}
            scoreError={scoreError}
            isScoring={isScoring}
            onRetry={onScore}
            selectedCandidate={selectedCandidate}
            alpha={status.alpha ?? null}
          />
        </div>
      ) : (
        <PublicScoringPanel
          candidates={candidates}
          candidatesPending={candidatesPending}
          candidatesError={candidatesError}
          onRetryCandidates={onRetryCandidates}
        />
      )}

      <HowToRead />
    </div>
  );
}

function PublicScoringPanel({
  candidates,
  candidatesPending,
  candidatesError,
  onRetryCandidates,
}: {
  candidates?: CandidateListData;
  candidatesPending: boolean;
  candidatesError?: unknown;
  onRetryCandidates: () => void;
}) {
  return (
    <section aria-labelledby="scoring-precomputed-title" className="space-y-3">
      <SectionHeader
        id="scoring-precomputed-title"
        title="Stored candidate predictions"
        description="Precomputed predictions for the label-blind candidate set. These come from the original research checkpoint, not the locally retrained model."
        icon={<Layers />}
      />

      {candidatesError ? (
        <ApiErrorState error={candidatesError} onRetry={onRetryCandidates} />
      ) : candidatesPending || !candidates ? (
        <ApiLoadingState label="Loading stored candidate predictions" rows={6} />
      ) : (
        <Card className="overflow-hidden">
          <Table>
            <TableCaption>
              Original research checkpoint. Precomputed for public viewing;
              live pair scoring is available in the local build.
            </TableCaption>
            <TableHeader>
              <TableRow>
                <TableHead>Candidate</TableHead>
                <TableHead>Target</TableHead>
                <TableHead>Anchor</TableHead>
                <TableHead className="text-right">p(ACTIVE)</TableHead>
                <TableHead>Conformal state</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {candidates.items.map((candidate) => (
                <TableRow key={candidate.candidate_id}>
                  <TableCell>
                    <p className="font-medium text-ink">
                      {candidateDisplayLabel(candidate)}
                    </p>
                    <p className="text-xs text-muted">
                      {candidate.candidate_id}
                    </p>
                  </TableCell>
                  <TableCell className="text-muted">
                    {candidate.gene_symbol} · {candidate.uniprot_accession}
                  </TableCell>
                  <TableCell>
                    <Badge tone="neutral" dot>
                      {candidate.anchor_tier}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {formatProbability(candidate.p_active)}
                  </TableCell>
                  <TableCell>
                    <Badge
                      tone={candidateStateTone[candidate.conformal_state] ?? "neutral"}
                      dot
                    >
                      {candidateStateLabel(candidate.conformal_state)}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      )}
    </section>
  );
}

function ScoringUnavailable({ status }: { status: FusionStatusData }) {
  const missing = status.missing?.length
    ? status.missing.join(", ")
    : "fusion artifact manifest";

  return (
    <div className="space-y-8">
      <ScoringHeader available={false} />

      <Alert
        tone="warning"
        title="Fusion V1 model artifacts are missing"
        icon={AlertTriangle}
      >
        Scoring needs the local model package and calibration artifacts. The
        page does not fall back to a recorded score or a fabricated value.
      </Alert>

      <Card className="p-5 sm:p-6">
        <div className="flex items-start gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-amber-soft text-amber">
            <ShieldAlert className="size-5" aria-hidden />
          </span>
          <div className="min-w-0">
            <h2 className="text-lg font-semibold text-ink">
              Scoring is not available
            </h2>
            <p className="mt-1 text-sm leading-6 text-muted">
              Missing: <span className="font-mono text-xs">{missing}</span>
            </p>
            <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">
              Rebuild the local model
            </p>
            <pre className="mt-2 overflow-x-auto rounded-md border border-border bg-[#f8fbfd] px-3 py-2 text-xs text-ink">
              python -m src.model.train_fusion_v1_reproduction
            </pre>
            <div className="mt-4 flex flex-wrap gap-2">
              <Button variant="secondary" asChild>
                <Link href="/models">
                  Review recorded evidence
                  <ArrowRight aria-hidden />
                </Link>
              </Button>
              <Button variant="ghost" asChild>
                <Link href="/overview">Back to overview</Link>
              </Button>
            </div>
          </div>
        </div>
      </Card>

      <HowToRead />
    </div>
  );
}

function PairFormCard({
  split,
  onSplitChange,
  variant = "reproduction",
  onVariantChange,
  mode,
  onModeChange,
  candidateId,
  onCandidateChange,
  candidates,
  candidatesPending,
  candidatesError,
  onRetryCandidates,
  selectedCandidate,
  smiles,
  sequence,
  onSmilesChange,
  onSequenceChange,
  onScore,
  isScoring,
  ready,
}: {
  split: string;
  onSplitChange: (value: string) => void;
  variant?: string;
  onVariantChange?: (value: string) => void;
  mode: ScoringMode;
  onModeChange: (value: ScoringMode) => void;
  candidateId?: string;
  onCandidateChange: (value: string) => void;
  candidates?: CandidateListData;
  candidatesPending: boolean;
  candidatesError?: unknown;
  onRetryCandidates: () => void;
  selectedCandidate?: Candidate;
  smiles: string;
  sequence: string;
  onSmilesChange: (value: string) => void;
  onSequenceChange: (value: string) => void;
  onScore: () => void;
  isScoring: boolean;
  ready: boolean;
}) {
  return (
    <Card className="min-w-0 overflow-hidden xl:col-span-5">
      <div className="border-b border-border/80 px-5 py-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <Dna className="size-5 text-blue" aria-hidden />
              <h2 className="text-lg font-semibold text-ink">Pair input</h2>
            </div>
            <p className="mt-1 text-xs leading-5 text-muted">
              Choose a split-specific model, then score a stored candidate or
              a custom compound-protein pair.
            </p>
          </div>
          <Badge tone="teal" size="sm" dot>
            Ready
          </Badge>
        </div>
      </div>

      <div className="space-y-5 p-5">
        {onVariantChange ? (
          <div className="space-y-1.5">
            <Label htmlFor="scoring-variant">Training set</Label>
            <Select value={variant} onValueChange={onVariantChange}>
              <SelectTrigger
                id="scoring-variant"
                aria-describedby="scoring-variant-hint"
                disabled={isScoring}
              >
                <SelectValue placeholder="Choose a model set" />
              </SelectTrigger>
              <SelectContent>
                {scoringVariants.map((item) => (
                  <SelectItem key={item.key} value={item.key}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <FieldHint id="scoring-variant-hint">
              Compare the row-capped 5k pilot against the model trained on all
              valid Network 1 pairs.
            </FieldHint>
          </div>
        ) : null}

        <div className="space-y-1.5">
          <Label htmlFor="scoring-split">Split-specific model</Label>
          <Select value={split} onValueChange={onSplitChange}>
            <SelectTrigger
              id="scoring-split"
              aria-describedby="scoring-split-hint"
              disabled={isScoring}
            >
              <SelectValue placeholder="Choose a split" />
            </SelectTrigger>
            <SelectContent>
              {[
                ["random", "Random"],
                ["drugcold", "Drug-cold"],
                ["targetcold", "Target-cold"],
                ["temporal", "Temporal"],
              ].map(([value, label]) => (
                <SelectItem key={value} value={value}>
                  {label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <FieldHint id="scoring-split-hint">
            Each split is a separate model trained for its own evaluation
            regime. Pick the regime that matches the claim you want to inspect.
          </FieldHint>
        </div>

        <Tabs
          value={mode}
          onValueChange={(value) => onModeChange(value as ScoringMode)}
        >
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="candidate">Stored candidate</TabsTrigger>
            <TabsTrigger value="custom">Custom pair</TabsTrigger>
          </TabsList>

          <TabsContent value="candidate" className="space-y-4">
            {candidatesError ? (
              <ApiErrorState
                error={candidatesError}
                onRetry={onRetryCandidates}
              />
            ) : candidatesPending ? (
              <ApiLoadingState label="Loading candidates" rows={2} />
            ) : !candidates?.items.length ? (
              <EmptyState
                title="No candidates found"
                body="The stored candidate artifact is unavailable in this checkout."
                icon={Dna}
              />
            ) : (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="scoring-candidate">Candidate pair</Label>
                  <Select
                    value={candidateId ?? selectedCandidate?.candidate_id}
                    onValueChange={onCandidateChange}
                    disabled={isScoring}
                  >
                    <SelectTrigger
                      id="scoring-candidate"
                      aria-describedby="scoring-candidate-hint"
                    >
                      <SelectValue placeholder="Choose a candidate" />
                    </SelectTrigger>
                    <SelectContent>
                      {candidates.items.map((candidate) => (
                        <SelectItem
                          key={candidate.candidate_id}
                          value={candidate.candidate_id}
                        >
                          {candidateDisplayLabel(candidate)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <FieldHint id="scoring-candidate-hint">
                    The candidate provides the compound SMILES and protein
                    sequence. The observed DTI label stays hidden.
                  </FieldHint>
                </div>

                {selectedCandidate ? (
                  <div className="rounded-md border border-border bg-[#f8fbfd] p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                      Selected candidate
                    </p>
                    <p className="mt-1 text-sm font-semibold leading-6 text-ink">
                      {candidateLongLabel(selectedCandidate)}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      <Badge
                        tone={
                          candidateStateTone[
                            selectedCandidate.conformal_state
                          ] ?? "neutral"
                        }
                        size="sm"
                        dot
                      >
                        {candidateStateLabel(
                          selectedCandidate.conformal_state,
                        )}
                      </Badge>
                      <Badge tone="blue" size="sm">
                        {selectedCandidate.anchor_tier} anchor
                      </Badge>
                      <Badge tone="neutral" size="sm">
                        Recorded p(ACTIVE){" "}
                        {formatProbability(selectedCandidate.p_active)}
                      </Badge>
                    </div>
                    <p className="mt-2 text-[11px] leading-5 text-muted">
                      The recorded state comes from the earlier candidate
                      pipeline. The locally retrained model may disagree.
                    </p>
                  </div>
                ) : null}
              </>
            )}
          </TabsContent>

          <TabsContent value="custom" className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="scoring-smiles">Compound SMILES</Label>
              <Textarea
                id="scoring-smiles"
                value={smiles}
                onChange={(event) => onSmilesChange(event.target.value)}
                placeholder="e.g. CC(=O)OC1=CC=CC=C1C(=O)O"
                maxLength={4096}
                rows={4}
                className="font-mono text-xs leading-5"
                aria-describedby="scoring-smiles-hint"
                disabled={isScoring}
              />
              <FieldHint id="scoring-smiles-hint">
                {smiles.length.toLocaleString("en-GB")} / 4,096 characters.
                RDKit validates the SMILES before scoring.
              </FieldHint>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="scoring-sequence">Protein sequence</Label>
              <Textarea
                id="scoring-sequence"
                value={sequence}
                onChange={(event) => onSequenceChange(event.target.value)}
                placeholder="One-letter amino-acid sequence"
                maxLength={20000}
                rows={7}
                className="break-all font-mono text-xs leading-5"
                aria-describedby="scoring-sequence-hint"
                disabled={isScoring}
              />
              <FieldHint id="scoring-sequence-hint">
                {sequence.length.toLocaleString("en-GB")} / 20,000 characters.
                Long sequences may be encoded in chunks.
              </FieldHint>
            </div>
          </TabsContent>
        </Tabs>

        <div className="space-y-3 border-t border-border/80 pt-4">
          <div className="flex items-start gap-2 rounded-md border border-border bg-[#f8fbfd] p-3">
            <Info className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
            <p className="text-xs leading-5 text-muted">
              The request is sent to the local API. There is no silent fallback
              and no fabricated score when the model is unavailable.
            </p>
          </div>
          <Button
            full
            onClick={onScore}
            loading={isScoring}
            loadingLabel="Scoring pair"
            disabled={!ready}
          >
            <Sparkles aria-hidden />
            Score with Fusion V1
          </Button>
          <p className="text-center text-[11px] leading-5 text-muted">
            Not for clinical or regulatory decisions.
          </p>
        </div>
      </div>
    </Card>
  );
}

function ResultCard({
  result,
  resultLabel,
  scoreError,
  isScoring,
  onRetry,
  selectedCandidate,
  alpha,
}: {
  result?: ScoringResult;
  resultLabel?: string;
  scoreError?: unknown;
  isScoring: boolean;
  onRetry: () => void;
  selectedCandidate?: Candidate;
  alpha: number | null;
}) {
  return (
    <Card className="flex min-h-[560px] min-w-0 flex-col overflow-hidden xl:col-span-7">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border/80 px-5 py-4">
        <div>
          <h2 className="text-base font-semibold text-ink">Result</h2>
          <p className="mt-0.5 text-xs leading-5 text-muted">
            Probability, conformal set, uncertainty, and provenance.
          </p>
        </div>
        <Badge
          tone={isScoring ? "blue" : result ? "purple" : "neutral"}
          size="sm"
          dot
        >
          {isScoring
            ? "Scoring"
            : result
              ? "Local result"
              : "No score yet"}
        </Badge>
      </div>

      <div className="flex-1 p-5">
        {scoreError ? (
          <ApiErrorState error={scoreError} onRetry={onRetry} />
        ) : isScoring && !result ? (
          <ApiLoadingState
            label="Encoding the pair and scoring with the local model"
            rows={5}
          />
        ) : result ? (
          <ScoreResult
            result={result}
            resultLabel={resultLabel}
            selectedCandidate={selectedCandidate}
            alpha={alpha}
          />
        ) : (
          <EmptyState
            title="Select or enter a pair to score"
            body="The result panel will show the temperature-scaled probabilities, the conformal sets, and the model provenance. A conformal set can be empty or contain both classes."
            icon={Dna}
          />
        )}
      </div>

      <div className="border-t border-border/80 bg-[#fbfdfe] px-5 py-4">
        <div className="flex items-start gap-2">
          <ShieldAlert className="mt-0.5 size-4 shrink-0 text-amber" aria-hidden />
          <p className="text-[11px] leading-5 text-muted">
            This is a locally retrained score; the original research
            12 checkpoint. It is a prioritisation signal, not evidence of
            activity, efficacy, safety, or causality.{" "}
            <Link
              href="/models"
              className="font-semibold text-blue underline-offset-4 hover:underline"
            >
              Compare with recorded evidence
            </Link>
            .
          </p>
        </div>
      </div>
    </Card>
  );
}

function ScoreResult({
  result,
  resultLabel,
  selectedCandidate,
  alpha,
}: {
  result: ScoringResult;
  resultLabel?: string;
  selectedCandidate?: Candidate;
  alpha: number | null;
}) {
  const data = result.envelope.data;
  const outcome = conformalOutcome(data.class_conditional);
  const label = scoreResultLabel(data);

  return (
    <div className="space-y-5">
      {outcome.isAbstain ? (
        <Alert tone="danger" title="Abstain" icon={ShieldAlert}>
          Neither class is included at alpha {alpha?.toFixed(2) ?? "0.10"}. Do
          not force this pair into a label.
        </Alert>
      ) : null}
      {outcome.isAmbiguous ? (
        <Alert tone="warning" title="Both classes remain plausible" icon={Info}>
          The conformal set contains both labels. Treat this pair as uncertain
          rather than choosing the higher probability.
        </Alert>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2">
        <ScoreStat
          label="P(ACTIVE)"
          value={formatProbability(data.p_active)}
          note="Temperature-scaled model probability"
          icon={Target}
          tone="purple"
        />
        <ScoreStat
          label="P(INACTIVE)"
          value={formatProbability(data.p_inactive)}
          note="Complement of P(ACTIVE)"
          icon={MinusCircle}
          tone="blue"
        />
        <ScoreStat
          label="Predicted label"
          value={data.predicted_label}
          note="Argmax probability, not a verdict"
          icon={Sparkles}
          tone="purple"
        />
        <ScoreStat
          label={
            <span className="inline-flex items-center gap-1">
              Class-conditional set
              <HelpTip
                term={contextHelp.uncertainty.term}
                definition={contextHelp.uncertainty.definition}
              />
            </span>
          }
          value={outcome.label}
          note={`Raw set: ${data.class_conditional || "not reported"}`}
          icon={outcome.isAbstain ? ShieldAlert : ShieldCheck}
          tone={outcome.tone}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="overflow-hidden rounded-md border border-border">
          <div className="border-b border-border/80 bg-[#f8fbfd] px-4 py-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">
              Probability table
            </p>
          </div>
          <Table>
            <TableCaption className="sr-only">
              Temperature-scaled model probabilities for inactive and active.
              These are not clinical risks.
            </TableCaption>
            <TableHeader>
              <TableRow>
                <TableHead>Label</TableHead>
                <TableHead className="text-right">Probability</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell className="font-medium text-ink">INACTIVE</TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatFour(data.p_inactive)}
                </TableCell>
              </TableRow>
              <TableRow>
                <TableCell className="font-medium text-ink">ACTIVE</TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatFour(data.p_active)}
                </TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </div>

        <div className="rounded-md border border-border p-4">
          <dl className="space-y-2.5 text-sm">
            <DetailRow label="Pair" value={label} />
            <DetailRow
              label="Marginal set"
              value={data.marginal || "Not reported"}
            />
            <DetailRow
              label="Class-conditional"
              value={data.class_conditional || "Not reported"}
            />
            <DetailRow
              label="Temperature"
              value={data.temperature.toFixed(3)}
            />
            <DetailRow
              label="Sequence length"
              value={`${formatCount(data.sequence_length)} residues`}
            />
            <DetailRow
              label="Split"
              value={scoringSplitLabel(data.split)}
            />
            <DetailRow
              label="Model"
              value={data.model_id}
              mono
            />
          </dl>
        </div>
      </div>

      {selectedCandidate && data.candidate_id ? (
        <CandidateComparison
          candidate={selectedCandidate}
          data={data}
          outcomeLabel={outcome.label}
          outcomeTone={outcome.tone}
        />
      ) : null}

      {data.notes?.length ? (
        <div className="rounded-md border border-border bg-[#f8fbfd] p-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">
            Score notes
          </p>
          <ul className="mt-2 space-y-1.5 text-xs leading-5 text-muted">
            {data.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {result.envelope.warnings?.length ? (
        <Alert tone="warning" title="API warnings">
          <ul className="space-y-1">
            {result.envelope.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </Alert>
      ) : null}

      <p className="border-t border-border/80 pt-3 text-[11px] leading-5 text-muted">
        Source: {result.envelope.meta.source}. Generated{" "}
        {formatTimestamp(result.envelope.meta.generated_at)} UTC. Request{" "}
        <span className="font-mono">
          {result.envelope.meta.request_id ?? "not recorded"}
        </span>
        {resultLabel ? ` for ${resultLabel}` : ""}.
      </p>
    </div>
  );
}

function CandidateComparison({
  candidate,
  data,
  outcomeLabel,
  outcomeTone,
}: {
  candidate: Candidate;
  data: FusionScoreData;
  outcomeLabel: string;
  outcomeTone: "teal" | "amber" | "red" | "neutral";
}) {
  const agrees = recordedCandidateAgrees(
    candidate.conformal_state,
    data.class_conditional,
  );

  return (
    <div className="rounded-md border border-border bg-[#f8fbfd] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">
          Recorded candidate vs locally retrained model
        </p>
        <Badge tone={agrees ? "blue" : "amber"} size="sm" dot>
          {agrees ? "Sets agree" : "Sets differ"}
        </Badge>
      </div>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <div className="rounded-md border border-border bg-surface p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
            Stored candidate artifact
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <Badge
              tone={candidateStateTone[candidate.conformal_state] ?? "neutral"}
              size="sm"
              dot
            >
              {candidateStateLabel(candidate.conformal_state)}
            </Badge>
            <span className="text-xs text-muted">
              p(ACTIVE) {formatProbability(candidate.p_active)}
            </span>
          </div>
        </div>
        <div className="rounded-md border border-border bg-surface p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
            Locally retrained score
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <Badge tone={outcomeTone} size="sm" dot>
              {outcomeLabel}
            </Badge>
            <span className="text-xs text-muted">
              p(ACTIVE) {formatProbability(data.p_active)}
            </span>
          </div>
        </div>
      </div>
      <p className="mt-3 text-xs leading-5 text-muted">
        {agrees
          ? "The sets agree on this pair. This is not validation, and the two pipelines can disagree elsewhere."
          : "The sets disagree. The candidate artifact and the locally retrained model are different pipelines; neither output is a label."}
      </p>
    </div>
  );
}

function ScoreStat({
  label,
  value,
  note,
  icon: Icon,
  tone,
}: {
  label: ReactNode;
  value: string;
  note: string;
  icon: LucideIcon;
  tone: "blue" | "teal" | "amber" | "red" | "purple" | "neutral";
}) {
  const toneClasses: Record<string, string> = {
    blue: "bg-blue-soft text-blue",
    teal: "bg-teal-soft text-teal",
    amber: "bg-amber-soft text-amber",
    red: "bg-red-soft text-red",
    purple: "bg-purple-soft text-purple",
    neutral: "bg-[#eef3f8] text-muted",
  };

  return (
    <div className="rounded-md border border-border bg-[#fbfdfe] p-4">
      <div className="flex items-start justify-between gap-3">
        <p className="text-xs font-medium text-muted">{label}</p>
        <span
          className={`flex size-7 items-center justify-center rounded-md ${toneClasses[tone]}`}
        >
          <Icon className="size-3.5" aria-hidden />
        </span>
      </div>
      <p className="mt-1.5 break-words text-2xl font-semibold tabular-nums text-ink">
        {value}
      </p>
      <p className="mt-1 text-[11px] leading-5 text-muted">{note}</p>
    </div>
  );
}

function DetailRow({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex items-start justify-between gap-3">
      <dt className="shrink-0 text-muted">{label}</dt>
      <dd
        className={`max-w-[220px] break-words text-right font-medium text-ink ${
          mono ? "font-mono text-xs" : ""
        }`}
      >
        {value}
      </dd>
    </div>
  );
}

function HowToRead() {
  return (
    <section className="space-y-3">
      <SectionHeader
        title="How to read a score"
        description="Three checks before a score means anything."
        icon={<Dna />}
      />
      <div className="grid gap-3 md:grid-cols-3">
        {[
          {
            title: "Start with provenance",
            body: "The score belongs to one split-specific retrained model. Check the split and model ID before comparing it with anything else.",
            icon: ShieldCheck,
          },
          {
            title: "Then check uncertainty",
            body: "A conformal set can contain both classes or be empty. Treat a wide or empty set as a stop signal for confident claims.",
            icon: Info,
          },
          {
            title: "Stop before a decision",
            body: "The dashboard is triage support. It does not label pairs, adjudicate evidence, or recommend treatment.",
            icon: ShieldAlert,
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.title} className="hover-lift p-5">
              <span className="flex size-9 items-center justify-center rounded-md bg-blue-soft text-blue">
                <Icon className="size-4" aria-hidden />
              </span>
              <h3 className="mt-3 text-base font-semibold">{item.title}</h3>
              <p className="mt-1.5 text-sm leading-6 text-muted">
                {item.body}
              </p>
            </Card>
          );
        })}
      </div>
    </section>
  );
}


