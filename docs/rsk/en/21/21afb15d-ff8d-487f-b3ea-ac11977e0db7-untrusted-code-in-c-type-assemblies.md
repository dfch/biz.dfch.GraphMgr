---
classification: null
created: '2026-12-22T20:53:56.494+01:00'
id: 21afb15d-ff8d-487f-b3ea-ac11977e0db7
status: open
type: rsk
updated: '2026-12-22T20:53:56.494+01:00'
version: 1.0.0
---

# Untrusted Code in C# Type Assemblies

## Cause

C# type definitions (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d) are loaded from assemblies at start and their behaviour (computed attributes, validation rules, hooks) runs inside the GraphMgr process with its full rights. .NET has no in-process sandbox (Code Access Security is not available in .NET).

## Trigger

An assembly with malicious or faulty code is put into the configured type directory and GraphMgr is started.

## Consequence

The code can read or change files, open network connections, start processes or call native code with the rights of GraphMgr, and so leak or damage data outside the graph.

## Scope

- Type system (C# types)
- Security of the host and the data directory

## Initial Assessment

### Probability 2

### Impact 4

## Strategy

reduce

## Mitigation

- Load C# type assemblies only from the configured directory (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff).
- At load time, check the types and members that each assembly references (with `System.Reflection.Metadata`) against an allow-list, and refuse to load an assembly that references anything outside it. Not allowed, at least: file and network access (`System.IO.*`, `System.Net.*`), process start (`System.Diagnostics.Process`), reflection and code generation (`System.Reflection.*`, `System.Reflection.Emit`; `Type.GetType` by name would bypass the list), native code (P/Invoke, `DllImport`) and `unsafe` code. Allowed: primitive types, `System.Collections.*`, `System.Text.*`, `System.Linq` and the GraphMgr type API.
- Optionally, accept only signed assemblies.

The allow-list is defence in depth, not a security boundary. Out-of-process execution of type code was considered and rejected: it puts inter-process communication into the write path (T3) and adds complexity.

## Residual Assessment

### Probability 1

### Impact 4

## Owner

Development lead (to be assigned).

## Tags

- security
- type-system
- csharp

## Source

FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22

## More Information

Related artifacts:

- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
