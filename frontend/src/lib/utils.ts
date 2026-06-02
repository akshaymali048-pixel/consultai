/**
 * CONSULTAI UI Utilities
 * Purpose: className merging helper for shadcn-style components.
 * Why it exists: Standard pattern for conditional Tailwind classes.
 * Dependencies: clsx, tailwind-merge.
 * Future extension: None — stable utility.
 */
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
