// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Reflection;
using ArchUnitNET.Loader;
using Arch = ArchUnitNET.Domain.Architecture;

namespace Biz.Dfch.GraphMgr.Architecture.Tests;

/// <summary>
/// Loads the assemblies that the architecture rules check.
/// </summary>
public static class SolutionArchitecture
{
    /// <summary>The file pattern of the assemblies of the solution.</summary>
    public const string AssemblyFilePattern = "Biz.Dfch.GraphMgr.*.dll";

    private static readonly Lazy<Arch> _solution = new(LoadSolution);

    /// <summary>
    /// Gets the architecture of every <c>Biz.Dfch.GraphMgr.*</c> assembly in the output directory of the test project:
    /// the core library and every project that the test project references (the future REST and MCP wrappers).
    /// </summary>
    public static Arch Solution => _solution.Value;

    /// <summary>Builds an architecture from the given assemblies, for example a fixture assembly.</summary>
    /// <param name="assemblies">The assemblies to load.</param>
    /// <returns>The architecture.</returns>
    public static Arch Load(params Assembly[] assemblies)
    {
        return new ArchLoader().LoadAssemblies(assemblies).Build();
    }

    private static Arch LoadSolution()
    {
        return new ArchLoader().LoadFilteredDirectory(AppContext.BaseDirectory, AssemblyFilePattern).Build();
    }
}
