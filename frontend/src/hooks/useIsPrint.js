import { useState, useEffect } from "react";

export function useIsPrint() {
  const [isPrint, setIsPrint] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("print");
    const update = () => setIsPrint(Boolean(mq.matches));
    update();
    const onChange = (e) => setIsPrint(Boolean(e.matches));
    if (mq.addEventListener) {
      mq.addEventListener("change", onChange);
    }
    const onBefore = () => setIsPrint(true);
    const onAfter = () => setIsPrint(false);
    window.addEventListener("beforeprint", onBefore);
    window.addEventListener("afterprint", onAfter);
    return () => {
      if (mq.removeEventListener) {
        mq.removeEventListener("change", onChange);
      }
      window.removeEventListener("beforeprint", onBefore);
      window.removeEventListener("afterprint", onAfter);
    };
  }, []);

  return isPrint;
}
