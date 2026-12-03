import Workspace from "./workspace";
export default async function Home({ searchParams }: { searchParams: Promise<{ asset?: string }> }) {
  const { asset } = await searchParams;
  return <Workspace initialAsset={asset || "GPU-0001"} />;
}
