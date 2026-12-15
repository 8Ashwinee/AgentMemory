# Separate project discovery from confirmed memory

**Status** Accepted for source preview

## Context

A fresh project can have thousands of commits and no decisions. A reverted dependency tells us about changes to a file. It rarely tells us what the next developer should do.

## Decisions and verification

1. **Consent and scope.** Begin with temporary repositories and explicit scan actions. Reuse the existing Git identity and database selection. Named projects cannot grant repository access.
2. **Reading.** Resolve HEAD once, enumerate the reachable window, use bounded Git batches for changes and blob sizes, and parse only local objects. A Git blob ID identifies historical bytes. An evidence SHA-256 is a separate digest.
3. **Analysis.** Retain structural identifiers and filtered short metadata. Give inferred relationships explicit rules. Avoid executing project code or importing a language runtime from it.
4. **Storage.** Cache commit and parser results by immutable inputs. Recompute the window and path context on refresh. A project lease serializes writers. Publish a complete worktree snapshot and its rows in a single transaction after a binding check. Keep review choices separate from the current snapshot.
5. **Access.** The CLI and loopback dashboard share review actions. MCP reads only. Human confirmation writes through existing decision or error APIs. A cleared scan must leave that memory intact.
6. **Evidence.** Exercise synthetic reverts, worktree isolation, rejected inputs, actual MCP calls and browser interactions. [Measurement notes and residual risks](../git-history-intelligence.md) describe the boundaries of this design.

## Consequences

Exact renames are deliberately conservative. An unchanged branch tip can still have a different reachable window after deepening a clone. Explicit refresh checks that window. Historical cache entries accumulate until cleared. The first version trades storage for faster restarts and avoids a second retrieval index.
