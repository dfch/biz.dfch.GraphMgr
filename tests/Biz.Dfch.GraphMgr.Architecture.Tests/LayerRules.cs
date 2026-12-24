// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Reflection;
using ArchUnitNET.Fluent;
using static ArchUnitNET.Fluent.ArchRuleDefinition;

namespace Biz.Dfch.GraphMgr.Architecture.Tests;

/// <summary>
/// The layer rules of GraphMgr (feat-25-ci-foundation, REQ-002; AGENTS.md, "Planned architecture"): the core
/// library is the single write path, and the REST API and the MCP server are thin wrappers over it. The wrappers
/// depend on the core library (<see cref="WrappersMustDependOnCore"/>), never the other way round
/// (<see cref="CoreMustNotDependOnWrappers"/>).
/// </summary>
/// <remarks>
/// <para>
/// Naming convention of the wrappers: every type of the REST API resides in a namespace that starts with
/// <c>Biz.Dfch.GraphMgr.Rest</c> (for example <c>Biz.Dfch.GraphMgr.Rest</c> or
/// <c>Biz.Dfch.GraphMgr.RestApi.Controllers</c>), and every type of the MCP server in a namespace that starts with
/// <c>Biz.Dfch.GraphMgr.Mcp</c>. The wrapper projects use the same names (<c>src/Biz.Dfch.GraphMgr.Rest*</c>,
/// <c>src/Biz.Dfch.GraphMgr.Mcp*</c>), and the architecture test project references them, so that
/// <see cref="SolutionArchitecture"/> loads them.
/// </para>
/// <para>
/// The rules take the assembly under test as a parameter, so that a test can apply them to another assembly, for
/// example a fixture that violates them on purpose.
/// </para>
/// </remarks>
public static class LayerRules
{
    /// <summary>The namespaces of the REST API and the MCP server (prefix match, see the remarks of the class).</summary>
    public const string WrapperNamespacePattern = @"^Biz\.Dfch\.GraphMgr\.(Rest|Mcp)[^.]*(\..+)?$";

    /// <summary>
    /// No type of the core library may depend on a type of the REST API or the MCP server.
    /// </summary>
    /// <param name="coreAssembly">The assembly that holds the core library.</param>
    /// <returns>The rule; check it against an architecture that contains <paramref name="coreAssembly"/>.</returns>
    /// <remarks>
    /// Until the wrappers exist, no type matches <see cref="WrapperNamespacePattern"/>. The rule then passes, because
    /// no dependency on such a type can exist; an empty set of forbidden types is not an error in ArchUnitNET. The
    /// rule keeps the default of ArchUnitNET that the checked types must not be empty (it does not call
    /// <c>WithoutRequiringPositiveResults</c>), and if the architecture does not contain
    /// <paramref name="coreAssembly"/>, ArchUnitNET throws <c>AssemblyDoesNotExistInArchitecture</c>. So the rule
    /// fails instead of passing vacuously.
    /// </remarks>
    public static IArchRule CoreMustNotDependOnWrappers(Assembly coreAssembly)
    {
        ArgumentNullException.ThrowIfNull(coreAssembly);

        return Types().That().ResideInAssembly(coreAssembly)
            .Should().NotDependOnAny(Types().That().ResideInNamespaceMatching(WrapperNamespacePattern))
            .Because("the REST API and the MCP server are thin wrappers over the core library (REQ-002)");
    }

    /// <summary>
    /// Every type of the REST API and the MCP server must depend on a type of the core library.
    /// </summary>
    /// <param name="coreAssembly">The assembly that holds the core library.</param>
    /// <returns>The rule; check it against an architecture that contains <paramref name="coreAssembly"/>.</returns>
    /// <remarks>
    /// Until the wrappers exist, no type matches <see cref="WrapperNamespacePattern"/>, so the set of checked types is
    /// empty. Unlike <see cref="CoreMustNotDependOnWrappers"/>, this rule calls <c>WithoutRequiringPositiveResults</c>:
    /// without it, ArchUnitNET fails a rule whose checked types are empty, so the rule would fail today, although no
    /// wrapper type can violate it. With it, the rule passes vacuously until the first wrapper project is added and
    /// referenced by the architecture test project (AGENTS.md, "Planned architecture"); from then on it checks every
    /// wrapper type. An architecture without <paramref name="coreAssembly"/> still makes ArchUnitNET throw.
    /// </remarks>
    public static IArchRule WrappersMustDependOnCore(Assembly coreAssembly)
    {
        ArgumentNullException.ThrowIfNull(coreAssembly);

        return Types().That().ResideInNamespaceMatching(WrapperNamespacePattern)
            .Should().DependOnAny(Types().That().ResideInAssembly(coreAssembly))
            .Because("the REST API and the MCP server are thin wrappers over the core library (REQ-002)")
            .WithoutRequiringPositiveResults();
    }
}
