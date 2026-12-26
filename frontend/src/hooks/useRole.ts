import { createContext, useContext } from "react";
import type { Role } from "../types";

export const RoleContext = createContext<Role>("viewer");
export const useIsAdmin = () => useContext(RoleContext) === "admin";
