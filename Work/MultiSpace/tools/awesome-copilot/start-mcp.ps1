<#
.SYNOPSIS
    Runs the Awesome Copilot MCP server locally over HTTP. Docker is not required.

.DESCRIPTION
    Ensures a sparse clone of microsoft/mcp-dotnet-samples exists under
    %LOCALAPPDATA%\awesome-copilot-mcp and then starts the server on port 5250.
    Set AWESOME_COPILOT_MCP_HOME to use a different location.

    Requires the .NET 10 SDK: winget install Microsoft.DotNet.SDK.10

.PARAMETER Action
    Start (default), Stop, Status, Update or Setup.

.PARAMETER Port
    HTTP port. Defaults to 5250, which matches the project launch profile.
#>
[CmdletBinding()]
param(
    [ValidateSet('Start', 'Stop', 'Status', 'Update', 'Setup')]
    [string]$Action = 'Start',
    [int]$Port = 5250
)

$ErrorActionPreference = 'Stop'

$ToolHome = if ($env:AWESOME_COPILOT_MCP_HOME) { $env:AWESOME_COPILOT_MCP_HOME } else { Join-Path $env:LOCALAPPDATA 'awesome-copilot-mcp' }
$RepoUrl = 'https://github.com/microsoft/mcp-dotnet-samples'
$RepoDir = Join-Path $ToolHome 'mcp-dotnet-samples'
$ProjectDir = Join-Path $RepoDir 'awesome-copilot/src/McpSamples.AwesomeCopilot.HybridApp'
$script:DotNetExecutable = $null

function Get-DotNetSdks {
    $dotnet = Get-Command dotnet.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    $candidates = @()
    if ($dotnet) {
        $candidates += $dotnet.Source
    }
    $personalDotNet = Join-Path $env:USERPROFILE '.dotnet\dotnet.exe'
    if ((Test-Path -LiteralPath $personalDotNet) -and $candidates -notcontains $personalDotNet) {
        $candidates += $personalDotNet
    }

    $script:DotNetExecutable = $null
    $availableSdks = @()
    foreach ($candidate in $candidates) {
        $sdks = @(& $candidate --list-sdks)
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to list SDKs using $candidate (exit code $LASTEXITCODE)."
        }
        $availableSdks += $sdks
        if (@($sdks | Where-Object { $_ -match '^10\.' }).Count -gt 0) {
            $script:DotNetExecutable = $candidate
            return $sdks
        }
    }
    return $availableSdks
}

function Assert-DotNetSdk {
    $sdks = Get-DotNetSdks
    if ($sdks.Count -eq 0) {
        throw "dotnet CLI or .NET SDK not found. Install the .NET 10 SDK first: winget install Microsoft.DotNet.SDK.10"
    }
    $hasTen = @($sdks | Where-Object { $_ -match '^10\.' })
    if ($hasTen.Count -eq 0) {
        throw ".NET 10 SDK is required but not installed. Found: $($sdks -join '; '). Install with: winget install Microsoft.DotNet.SDK.10"
    }
}

function Initialize-Repo {
    if (Test-Path (Join-Path $RepoDir '.git')) {
        Write-Host "Repository found: $RepoDir"
        return
    }

    New-Item -ItemType Directory -Force -Path $ToolHome | Out-Null
    Write-Host "Cloning $RepoUrl ..."
    & git clone --depth 1 --filter=blob:none --sparse $RepoUrl $RepoDir
    if ($LASTEXITCODE -ne 0) {
        throw 'git clone failed.'
    }

    & git -C $RepoDir sparse-checkout set awesome-copilot shared
    if ($LASTEXITCODE -ne 0) {
        throw 'git sparse-checkout failed.'
    }

    if (-not (Test-Path $ProjectDir)) {
        throw "Project directory not found after clone: $ProjectDir"
    }
}

function Update-Repo {
    Initialize-Repo
    Write-Host 'Fetching latest sample source ...'
    & git -C $RepoDir fetch --depth 1 origin main
    if ($LASTEXITCODE -ne 0) {
        throw 'git fetch failed.'
    }
    & git -C $RepoDir reset --hard FETCH_HEAD
    if ($LASTEXITCODE -ne 0) {
        throw 'git reset failed.'
    }
    Write-Host 'Repository updated.'
}

function Get-Listener {
    try {
        return @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop)
    }
    catch {
        return @()
    }
}

function Stop-Server {
    $listeners = Get-Listener
    if ($listeners.Count -eq 0) {
        Write-Host "Nothing is listening on port $Port."
        return
    }

    $processIds = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
    foreach ($processId in $processIds) {
        $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
        if ($null -ne $process) {
            Write-Host "Stopping $($process.ProcessName) (PID $processId) ..."
            Stop-Process -Id $processId -Force
        }
    }
    Write-Host 'Stopped.'
}

function Show-Status {
    $sdks = Get-DotNetSdks
    if ($sdks.Count -eq 0) {
        Write-Host 'dotnet SDK: none'
    }
    else {
        Write-Host 'dotnet SDKs:'
        $sdks | ForEach-Object { Write-Host "  $_" }
    }

    Write-Host "Repository: $(if (Test-Path (Join-Path $RepoDir '.git')) { $RepoDir } else { 'not cloned' })"

    $listeners = Get-Listener
    if ($listeners.Count -eq 0) {
        Write-Host "MCP server: not running (port $Port is free)"
    }
    else {
        Write-Host "MCP server: listening on http://localhost:$Port/mcp"
    }
}

function Start-Server {
    Assert-DotNetSdk
    Initialize-Repo

    if ((Get-Listener).Count -gt 0) {
        Write-Host "Server already listening on http://localhost:$Port/mcp"
        return
    }

    Write-Host ''
    Write-Host "Starting awesome-copilot MCP server (HTTP)"
    Write-Host "Endpoint: http://localhost:$Port/mcp"
    Write-Host 'Keep this terminal open. Press Ctrl+C to stop.'
    Write-Host ''

    Push-Location $ProjectDir
    try {
        & $script:DotNetExecutable run --project $ProjectDir --launch-profile http -- --http
        if ($LASTEXITCODE -ne 0) {
            throw "dotnet run failed with exit code $LASTEXITCODE."
        }
    }
    finally {
        Pop-Location
    }
}

switch ($Action) {
    'Setup' {
        Assert-DotNetSdk
        Initialize-Repo
        Write-Host "Ready. Project: $ProjectDir"
    }
    'Update' {
        Update-Repo
    }
    'Status' {
        Show-Status
    }
    'Stop' {
        Stop-Server
    }
    default {
        Start-Server
    }
}
