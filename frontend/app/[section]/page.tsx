import Workspace from "../workspace";
export default async function Section({ params, searchParams }: { params: Promise<{ section: string }>; searchParams: Promise<{ asset?: string }> }) {
  const [{ section }, { asset }] = await Promise.all([params, searchParams]);
  return <Workspace section={section} initialAsset={asset || "GPU-0001"} />;
}
