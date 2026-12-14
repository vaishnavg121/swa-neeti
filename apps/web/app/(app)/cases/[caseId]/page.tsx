import { Workspace } from "@/components/workspace/Workspace";

export default async function CasePage({ params }: { params: Promise<{ caseId: string }> }) {
  const { caseId } = await params;
  return <Workspace key={caseId} caseId={caseId} />;
}
