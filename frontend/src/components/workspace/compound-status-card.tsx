"use client";

import { BookOpenIcon, ShieldCheckIcon, WrenchIcon } from "lucide-react";
import { type ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ArtifactFileList } from "@/components/workspace/artifacts/artifact-file-list";
import { useI18n } from "@/core/i18n/hooks";
import { type AgentThreadState, useThreadStateValues } from "@/core/threads";
import { cn } from "@/lib/utils";

function Section({
  icon,
  title,
  items,
}: {
  icon: ReactNode;
  title: string;
  items: string[];
}) {
  if (items.length === 0) {
    return null;
  }

  return (
    <section className="space-y-2">
      <div className="text-muted-foreground flex items-center gap-2 text-xs font-medium tracking-wide uppercase">
        {icon}
        <span>{title}</span>
      </div>
      <ul className="space-y-1">
        {items.map((item) => (
          <li
            key={item}
            className="text-sm break-all rounded-md border px-3 py-2"
          >
            {item}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function CompoundStatusCard({
  className,
  state,
  threadId,
}: {
  className?: string;
  state: AgentThreadState;
  threadId: string;
}) {
  const { t } = useI18n();
  const { data } = useThreadStateValues(threadId);
  const effectiveState = {
    ...data,
    ...state,
  } as AgentThreadState;
  const mode = effectiveState.compound_mode;
  const knowledgeRefs = effectiveState.project_knowledge_refs ?? [];
  const recommendedChecks = effectiveState.compound_recommended_checks ?? [];
  const governanceArtifacts = effectiveState.compound_governance_artifacts ?? [];

  if (
    !mode &&
    knowledgeRefs.length === 0 &&
    recommendedChecks.length === 0 &&
    governanceArtifacts.length === 0
  ) {
    return null;
  }

  return (
    <Card
      className={cn(
        "bg-background/80 gap-4 border-dashed py-4 shadow-none backdrop-blur-sm",
        className,
      )}
    >
      <CardHeader className="gap-3 px-4">
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle>{t.workspace.compoundStatusTitle}</CardTitle>
          {mode ? <Badge variant="secondary">{mode}</Badge> : null}
        </div>
        <CardDescription>
          {t.workspace.compoundStatusDescription}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 px-4">
        <Section
          icon={<BookOpenIcon className="size-3.5" />}
          title={t.workspace.compoundKnowledgeRefs}
          items={knowledgeRefs}
        />
        <Section
          icon={<WrenchIcon className="size-3.5" />}
          title={t.workspace.compoundRecommendedChecks}
          items={recommendedChecks}
        />
        {governanceArtifacts.length > 0 ? (
          <section className="space-y-2">
            <div className="text-muted-foreground flex items-center gap-2 text-xs font-medium tracking-wide uppercase">
              <ShieldCheckIcon className="size-3.5" />
              <span>{t.workspace.compoundGovernanceReports}</span>
            </div>
            <ArtifactFileList files={governanceArtifacts} threadId={threadId} />
          </section>
        ) : null}
      </CardContent>
    </Card>
  );
}
