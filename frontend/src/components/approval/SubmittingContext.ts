"use client";

import { createContext } from "react";

// True while a decision is being sent to the backend, so the card can disable its buttons.
export const SubmittingContext = createContext<boolean>(false);
