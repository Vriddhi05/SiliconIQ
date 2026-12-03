import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SiliconIQ | GPU lifecycle intelligence",
  description: "Experimental GPU health, lifecycle, and evidence workspace. Synthetic data is clearly identified.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
