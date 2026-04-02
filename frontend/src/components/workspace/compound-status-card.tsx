"use client";

import { BookOpenIcon, ShieldCheckIcon, WrenchIcon } from "lucide-react";
import { type ReactNode, useMemo } from "react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ArtifactFileList } from "@/components/workspace/artifacts/artifact-file-list";
import { useArtifactContent } from "@/core/artifacts/hooks";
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

type GovernanceArtifactPayload = {
  error?: string;
  raw?: {
    status?: string;
    findings?: Array<Record<string, unknown>>;
  };
  review?: {
    findings?: Array<Record<string, unknown>>;
  };
  evidence?: {
    status?: string;
  };
  policy?: {
    action?: string;
  };
};

function countFindingsBySeverity(findings: Array<Record<string, unknown>>) {
  let blocking = 0;
  let warnings = 0;

  for (const finding of findings) {
    const severity = typeof finding.severity === "string" ? finding.severity : "unknown";
    if (severity === "critical" || severity === "high") {
      blocking += 1;
    } else {
      warnings += 1;
    }
  }

  return {
    total: findings.length,
    blocking,
    warnings,
  };
}

function GovernanceReportSummary({
  filepath,
  threadId,
}: {
  filepath: string;
  threadId: string;
}) {
  const { t } = useI18n();
  const { content, isLoading } = useArtifactContent({
    filepath,
    threadId,
    enabled: true,
  });

  const parsed = useMemo(() => {
    if (!content) {
      return null;
    }
    try {
      return JSON.parse(content) as GovernanceArtifactPayload;
    } catch {
      return null;
    }
  }, [content]);

  const status =
    parsed?.evidence?.status ??
    parsed?.raw?.status ??
    (parsed?.error ? "adapter_error" : "unknown");
  const policyAction = parsed?.policy?.action ?? "unknown";
  const findings = parsed?.review?.findings ?? parsed?.raw?.findings ?? [];
  const counts = countFindingsBySeverity(findings);

  return (
    <div className="space-y-2 rounded-md border px-3 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="text-sm font-medium break-all">{filepath.split("/").pop()}</div>
        <Badge variant="outline">{status}</Badge>
        <Badge
          variant={policyAction === "fail_closed" ? "destructive" : "secondary"}
        >
          {policyAction}
        </Badge>
      </div>
      {isLoading ? (
        <div className="text-muted-foreground text-sm">{t.workspace.compoundGovernanceLoading}</div>
      ) : null}
      {!isLoading ? (
        <div className="text-muted-foreground flex flex-wrap gap-4 text-sm">
          <span>
            {t.workspace.compoundGovernanceFindings}: {counts.total}
          </span>
          <span>
            {t.workspace.compoundGovernanceBlocking}: {counts.blocking}
          </span>
          <span>
            {t.workspace.compoundGovernanceWarnings}: {counts.warnings}
          </span>
          {parsed?.error ? (
            <span>
              {t.workspace.compoundGovernanceError}: {parsed.error}
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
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
  const autoReason = effectiveState.compound_auto_reason;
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
        {autoReason ? (
          <CardDescription>{t.workspace.compoundAutoReasonLabel}: {autoReason}</CardDescription>
        ) : null}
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
            <div className="space-y-2">
              {governanceArtifacts.map((filepath) => (
                <GovernanceReportSummary
                  key={filepath}
                  filepath={filepath}
                  threadId={threadId}
                />
              ))}
            </div>
            <ArtifactFileList files={governanceArtifacts} threadId={threadId} />
          </section>
        ) : null}
      </CardContent>
    </Card>
  );
}
