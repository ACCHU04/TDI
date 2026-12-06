"use client";

import { useState } from "react";

import { ApiErrorState, ApiLoadingState } from "@/components/api-states";
import { EmptyState } from "@/components/ui/empty-state";
import { useDisease, useDiseases } from "@/lib/api/queries";

import {
  DiseaseDetail,
  DiseaseHeader,
  DiseaseSearchPanel,
} from "./disease-view";

const DEFAULT_QUERY = "bilateral breast cancer";

export function DiseaseContent({
  initialQuery,
}: {
  initialQuery?: string;
} = {}) {
  const startingQuery = initialQuery?.trim() || DEFAULT_QUERY;
  const [query, setQuery] = useState(startingQuery);
  const [submittedQuery, setSubmittedQuery] = useState(startingQuery);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [proteinLimit, setProteinLimit] = useState(6);
  const [compoundLimit, setCompoundLimit] = useState(3);

  const searchQuery = useDiseases({ q: submittedQuery, limit: 12 });
  const search = searchQuery.data?.data;
  const results = search?.items ?? [];
  const activeDiseaseId =
    selectedId && results.some((item) => item.disease_id === selectedId)
      ? selectedId
      : results[0]?.disease_id;
  const activeDisease = results.find(
    (item) => item.disease_id === activeDiseaseId,
  );

  const detailQuery = useDisease(activeDiseaseId ?? "", {
    proteins: proteinLimit,
    compounds: compoundLimit,
    association_limit: 50,
  });

  function handleSearch(value: string) {
    const next = value.trim();
    setQuery(next);
    setSubmittedQuery(next);
    setSelectedId(null);
  }

  return (
    <div className="space-y-8">
      <DiseaseHeader />
      <DiseaseSearchPanel
        query={query}
        search={search}
        selectedId={activeDiseaseId}
        isSearching={searchQuery.isFetching}
        error={searchQuery.isError ? searchQuery.error : undefined}
        onQueryChange={setQuery}
        onSearch={handleSearch}
        onSelectDisease={setSelectedId}
        onRetry={() => searchQuery.refetch()}
      />

      {searchQuery.isError ? null : searchQuery.isPending ? (
        <ApiLoadingState label="Searching the disease index" rows={4} />
      ) : results.length === 0 ? null : !activeDiseaseId ? (
        <EmptyState
          title="No disease selected"
          body="Search for a disease to inspect its curated proteins and measured compound links."
        />
      ) : detailQuery.isPending ? (
        <ApiLoadingState
          label={`Loading ${activeDisease?.name ?? "the selected disease"}`}
          rows={6}
        />
      ) : detailQuery.isError ? (
        <ApiErrorState
          error={detailQuery.error}
          onRetry={() => detailQuery.refetch()}
        />
      ) : detailQuery.data ? (
        <DiseaseDetail
          detail={detailQuery.data.data}
          meta={detailQuery.data.meta}
          isFetching={detailQuery.isFetching}
          proteinLimit={proteinLimit}
          compoundLimit={compoundLimit}
          onProteinLimitChange={setProteinLimit}
          onCompoundLimitChange={setCompoundLimit}
        />
      ) : null}
    </div>
  );
}
