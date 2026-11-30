import { ProductDetailClient } from "./ProductDetailClient";

export function generateStaticParams() {
  const baseIds = ["demo-sofa-001", "demo-sofa-002", "demo-sofa-003", "demo-sofa-004", "demo-sofa-005", "demo-sofa-006"];
  const wilayaIds = Array.from({ length: 58 }, (_, i) => `demo-sofa-w${String(i + 1).padStart(2, "0")}`);
  return [...baseIds, ...wilayaIds].map((id) => ({ id }));
}

export default async function ProductDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ProductDetailClient id={id} />;
}
