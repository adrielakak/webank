import { useEffect, useRef, useState, type ReactNode } from "react";

function prefersReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function easeOutCubic(t: number): number {
  return 1 - Math.pow(1 - t, 3);
}

interface CountUpNumberProps {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  durationMs?: number;
  className?: string;
  locale?: boolean;
}

/**
 * Smooth rAF-driven numeric counter (anchored strictly on rAF `now`).
 * Tweens on initial scroll-into-view and whenever `value` updates.
 */
export function CountUpNumber({
  value,
  decimals = 0,
  prefix = "",
  suffix = "",
  durationMs = 760,
  className = "",
  locale = false,
}: CountUpNumberProps) {
  const ref = useRef<HTMLSpanElement>(null);
  const prevRef = useRef<number>(0);
  const [hasEntered, setHasEntered] = useState(false);
  const [display, setDisplay] = useState<number>(() => (prefersReducedMotion() ? value : 0));

  useEffect(() => {
    const el = ref.current;
    if (!el || hasEntered) return;
    if (prefersReducedMotion() || typeof IntersectionObserver === "undefined") {
      setHasEntered(true);
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setHasEntered(true);
          io.disconnect();
        }
      },
      { threshold: 0.2 }
    );
    io.observe(el);
    return () => io.disconnect();
  }, [hasEntered]);

  useEffect(() => {
    if (!hasEntered) return;
    if (prefersReducedMotion()) {
      prevRef.current = value;
      setDisplay(value);
      return;
    }
    const from = prevRef.current;
    const to = value;
    if (from === to) {
      setDisplay(to);
      return;
    }
    let rafId = 0;
    let startTs = 0;
    const tick = (now: number) => {
      if (!startTs) startTs = now;
      const elapsed = now - startTs;
      const p = Math.min(1, elapsed / durationMs);
      const cur = from + (to - from) * easeOutCubic(p);
      setDisplay(cur);
      if (p < 1) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        prevRef.current = to;
        setDisplay(to);
      }
    };
    rafId = window.requestAnimationFrame(tick);
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      prevRef.current = to;
    };
  }, [hasEntered, value, durationMs]);

  const formatted = locale
    ? Math.round(display).toLocaleString("en-US")
    : display.toFixed(decimals);

  return (
    <span ref={ref} className={`tabular-nums ${className}`}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  );
}

interface ScrollRevealProps {
  children: ReactNode;
  delayMs?: number;
  offsetY?: number;
  className?: string;
}

/**
 * Safari macOS 27.3+ safe scroll reveal:
 * Driven via requestAnimationFrame anchored on `now` (bypasses WebKit Bug 299809
 * Threaded Time-based Animations and avoids will-change GPU layer teardown).
 */
export function ScrollReveal({
  children,
  delayMs = 0,
  offsetY = 16,
  className = "",
}: ScrollRevealProps) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    if (prefersReducedMotion() || typeof IntersectionObserver === "undefined") {
      el.style.opacity = "1";
      el.style.transform = "translate3d(0, 0, 0)";
      return;
    }

    el.style.opacity = "0";
    el.style.transform = `translate3d(0, ${offsetY}px, 0)`;

    let rafId = 0;
    let started = false;

    const animateIn = () => {
      if (started) return;
      started = true;
      let startTs = 0;
      const duration = 520;
      const step = (now: number) => {
        if (!startTs) startTs = now + delayMs;
        if (now < startTs) {
          rafId = window.requestAnimationFrame(step);
          return;
        }
        const p = Math.min(1, (now - startTs) / duration);
        const eased = easeOutCubic(p);
        el.style.opacity = eased.toFixed(3);
        const y = offsetY * (1 - eased);
        el.style.transform = `translate3d(0, ${y.toFixed(2)}px, 0)`;
        if (p < 1) {
          rafId = window.requestAnimationFrame(step);
        } else {
          el.style.opacity = "1";
          el.style.transform = "translate3d(0, 0, 0)";
        }
      };
      rafId = window.requestAnimationFrame(step);
    };

    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          io.disconnect();
          animateIn();
        }
      },
      { threshold: 0.08, rootMargin: "0px 0px -32px 0px" }
    );
    io.observe(el);

    return () => {
      io.disconnect();
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [delayMs, offsetY]);

  return (
    <div ref={ref} className={className}>
      {children}
    </div>
  );
}
