# PreToolUse hook for the Bash tool: blocks commands that match dangerous patterns
# and tells Claude (and the user) exactly why. Reads the hook JSON from stdin.
# Pattern matching is text-based, so a dangerous string inside quotes (e.g. an echo)
# is also blocked. That is a deliberate fail-safe trade-off.

$payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
$command = [string]$payload.tool_input.command
if (-not $command) { exit 0 }

# Each rule: a regex and the reason shown when it matches.
$rules = @(
    @{ Pattern = '(?<![\w./-])rm\s+(-[a-zA-Z]*[rRfF][a-zA-Z]*|--recursive|--force)(\s|$)'
       Reason  = "'rm' with -r/-f/-rf deletes files or whole folders recursively or without confirmation, and deleted files are not recoverable from a recycle bin." },
    @{ Pattern = '(?<![\w./-])rm\s+(.*\s)?(/|~/?|\*|\.\*?)(\s|$)'
       Reason  = "'rm' aimed at the root folder, home folder, current folder or a bare wildcard could wipe far more than intended." },
    @{ Pattern = '(?<![\w./-])rmdir\s+/s|(?<![\w./-])del\s+.*(/s|/f|/q)|(?<![\w./-])rd\s+/s'
       Reason  = "Windows recursive/forced delete (rmdir /s, del /f /s /q, rd /s) removes folder trees without confirmation." },
    @{ Pattern = 'git\s+reset\s+--hard'
       Reason  = "'git reset --hard' discards all uncommitted changes permanently." },
    @{ Pattern = 'git\s+clean\s+(-[a-zA-Z]*f|--force)'
       Reason  = "'git clean -f' permanently deletes untracked files." },
    @{ Pattern = 'git\s+push\s+.*(--force|-f(\s|$))'
       Reason  = "A force push can overwrite other people's commits on the remote branch." },
    @{ Pattern = '(?<![\w./-])(mkfs(\.\w+)?|dd\s+.*of=/dev/|format\s+[a-zA-Z]:)'
       Reason  = "Formatting a disk or writing raw data to a device destroys everything on it." },
    @{ Pattern = '(chmod|chown)\s+(-R|--recursive)\s+.*(777|/\s*$)'
       Reason  = "Recursive permission or ownership changes on broad paths can break the system or expose files." },
    @{ Pattern = '(curl|wget)\s+[^|]*\|\s*(sudo\s+)?(ba|z)?sh'
       Reason  = "Piping a download straight into a shell runs unreviewed remote code." },
    @{ Pattern = '(?<![\w./-])(shutdown|reboot|halt)(\s|$)'
       Reason  = "Shutting down or rebooting the machine would interrupt your session and any unsaved work." }
)

foreach ($rule in $rules) {
    if ($command -match $rule.Pattern) {
        $reason = "BLOCKED by project safety hook. $($rule.Reason) Command was: $command. " +
                  "If this is truly intended, ask the user to run it themselves or to approve changing the hook."
        @{
            hookSpecificOutput = @{
                hookEventName            = 'PreToolUse'
                permissionDecision       = 'deny'
                permissionDecisionReason = $reason
            }
        } | ConvertTo-Json -Compress -Depth 5
        exit 0
    }
}
exit 0
