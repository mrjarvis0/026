import type { Metadata } from "next";
import { MarketView } from "@/components/MarketView";
import { Footer, Nav } from "@/components/Nav";
import { Reveal } from "@/components/Reveal";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "market — 026" };

export default function MarketPage() {
  return (
    <>
      <Nav current="market" />
      <main className="mx-auto max-w-7xl px-4 pt-28 pb-16 sm:px-6">
        <Reveal>
          <p className="font-pixel text-[11px] uppercase tracking-[0.3em] text-accent">A005 · Market Data Intelligence</p>
          <h1 className="mt-4 text-5xl font-medium tracking-tight text-ink sm:text-6xl">
            Market. <span className="font-serif text-[1.1em] italic text-accent-hi">Fifty at a glance. One in full.</span>
          </h1>
          <p className="mt-5 max-w-2xl text-[15px] leading-relaxed text-soft">
            The top USDT pairs show price and direction. Pick one and A005 streams its order book, flow and perpetual futures. Every number is a
            measurement from Binance public data; a dash means it was not observed. Nothing here is a forecast or advice.
          </p>
        </Reveal>
        <MarketView startCommand="python -m agents.A005_Market_Data_Intelligence.cli run" />
      </main>
      <Footer current="market" />
    </>
  );
}
