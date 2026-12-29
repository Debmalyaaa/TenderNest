import React, { useSyncExternalStore } from "react";
function subscribe(callback) {
  window.addEventListener("hashchange", callback);
  return () => window.removeEventListener("hashchange", callback);
}
export function usePathname() {
  return useSyncExternalStore(subscribe, () => location.hash === "#knowledge-base" ? "/knowledge-base" : "/");
}
export default function Link({href, children, ...props}) {
  const target = href === "/knowledge-base" ? "#knowledge-base" : children === "RFPs" || typeof children?.[0] === "string" ? "#rfps" : "#dashboard";
  return <a href={target} {...props}>{children}</a>;
}
