#Requires -Version 7.0

param(
    [Parameter(Mandatory = $false)]
    [string]$DraftPath,

    [Parameter(Mandatory = $false)]
    [string]$Title,

    [Parameter(Mandatory = $false)]
    [string]$Body,

    [Parameter(Mandatory = $false)]
    [string]$Repo = "microsoft/BCApps",

    [Parameter(Mandatory = $false)]
    [string]$GhPath
)

function Resolve-GitHubCli {
    if ($GhPath) {
        if (-not [System.IO.Path]::IsPathRooted($GhPath) -or
            -not (Test-Path -LiteralPath $GhPath -PathType Leaf)) {
            throw "GitHub CLI path is invalid: '$GhPath'. Provide an absolute path to the installed gh executable with -GhPath, or submit the draft manually."
        }
        $command = Get-Command -Name $GhPath -CommandType Application -ErrorAction SilentlyContinue
        if (-not $command) {
            throw "GitHub CLI executable could not be resolved at '$GhPath'. Check -GhPath, or submit the draft manually."
        }
        return $command
    }

    $command = Get-Command -Name gh -ErrorAction SilentlyContinue
    if ($command) {
        return $command
    }

    if ($IsWindows) {
        foreach ($directory in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA)) {
            if (-not $directory) {
                continue
            }
            $candidate = Join-Path $directory 'GitHub CLI\gh.exe'
            if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                $command = Get-Command -Name $candidate -CommandType Application -ErrorAction SilentlyContinue
                if ($command) {
                    return $command
                }
            }
        }
    }

    throw "GitHub CLI (gh) was not found on PATH or in standard Windows install locations. If already installed elsewhere, provide its absolute executable path with -GhPath; otherwise install GitHub CLI for automated submission or submit the draft manually. No issue was created."
}

function Parse-Repo {
    param(
        [Parameter(Mandatory = $true)]
        [string]$RepoName
    )

    $m = [regex]::Match($RepoName, '^(?<owner>[^/]+)/(?<name>[^/]+)$')
    if (-not $m.Success) {
        throw "Invalid repo format '$RepoName'. Expected 'owner/name'."
    }

    return @{
        Owner = $m.Groups['owner'].Value
        Name = $m.Groups['name'].Value
    }
}

function Get-IssueTypeId {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Owner,

        [Parameter(Mandatory = $true)]
        [string]$Name,

        [Parameter(Mandatory = $true)]
        [string]$IssueTypeName
    )

    $query = 'query($owner:String!, $name:String!) { repository(owner:$owner, name:$name) { issueTypes(first:100) { nodes { id name } } } }'
    $response = & $script:GitHubCommand api graphql --hostname github.com -f query="$query" -f owner="$Owner" -f name="$Name"
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($response)) {
        throw "Could not query issue types for repository $Owner/$Name. Check repository access and network connectivity, or submit the draft manually. No issue was created."
    }

    $json = $response | ConvertFrom-Json
    $issueTypeId = $json.data.repository.issueTypes.nodes |
        Where-Object { $_.name -eq $IssueTypeName } |
        Select-Object -First 1 -ExpandProperty id

    if ([string]::IsNullOrWhiteSpace($issueTypeId)) {
        throw "Could not resolve issue type '$IssueTypeName' for repository $Owner/$Name. Check repository support and permissions, or submit the draft manually. No issue was created."
    }

    return $issueTypeId
}

function Set-IssueType {
    param(
        [Parameter(Mandatory = $true)]
        [string]$IssueNodeId,

        [Parameter(Mandatory = $true)]
        [string]$IssueTypeId
    )

    $mutation = 'mutation($issueId:ID!, $issueTypeId:ID!) { updateIssue(input:{id:$issueId, issueTypeId:$issueTypeId}) { issue { number } } }'
    & $script:GitHubCommand api graphql --hostname github.com -f query="$mutation" -f issueId="$IssueNodeId" -f issueTypeId="$IssueTypeId" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to assign issue type Task."
    }
}

if ($DraftPath) {
    if (-not (Test-Path -LiteralPath $DraftPath)) {
        throw "Draft file not found: $DraftPath"
    }

    $draft = Get-Content -LiteralPath $DraftPath -Raw
    $match = [regex]::Match($draft, '(?ms)^##\s+Title\s*$\s*(?<title>[^\r\n]+)\s*(?<body>.*)$')

    if (-not $match.Success) {
        throw "Draft format error: missing '## Title' section or title value."
    }

    $Title = $match.Groups['title'].Value.Trim()
    $Body = $match.Groups['body'].Value.TrimStart()
}

if ([string]::IsNullOrWhiteSpace($Title)) {
    throw "Title is required. Provide -DraftPath or -Title."
}

if ([string]::IsNullOrWhiteSpace($Body)) {
    throw "Body is required. Provide -DraftPath or -Body."
}

$repoParts = Parse-Repo -RepoName $Repo
$script:GitHubCommand = Resolve-GitHubCli
& $script:GitHubCommand auth status --hostname github.com | Out-Null
if ($LASTEXITCODE -ne 0) {
    $loginCommand = if ($script:GitHubCommand.CommandType -eq 'Application') {
        "& '" + $script:GitHubCommand.Source.Replace("'", "''") + "' auth login --hostname github.com"
    } else {
        'gh auth login --hostname github.com'
    }
    throw "GitHub CLI authentication for GitHub.com is unavailable. Run $loginCommand yourself, or submit the draft manually. No issue was created."
}
$issueTypeId = Get-IssueTypeId -Owner $repoParts.Owner -Name $repoParts.Name -IssueTypeName 'Task'

$createResponse = & $script:GitHubCommand api --hostname github.com --method POST "/repos/$($repoParts.Owner)/$($repoParts.Name)/issues" -f title="$Title" -f body="$Body"
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($createResponse)) {
    throw "Failed to create issue via gh api."
}

$createdIssue = $createResponse | ConvertFrom-Json
if (-not $createdIssue.node_id -or -not $createdIssue.html_url) {
    throw "Issue was created but response did not contain expected fields."
}

try {
    Set-IssueType -IssueNodeId $createdIssue.node_id -IssueTypeId $issueTypeId
} catch {
    throw "Issue $($createdIssue.html_url) was created, but Task type assignment failed. Do not create another issue; check this existing issue and repository permissions. $($_.Exception.Message)"
}

Write-Output ("Extensibility request {0} ({1}) is created." -f $createdIssue.number, $createdIssue.html_url)

if ($DraftPath -and (Test-Path -LiteralPath $DraftPath)) {
    Remove-Item -LiteralPath $DraftPath -Force
}
