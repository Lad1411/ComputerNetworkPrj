<#
.SYNOPSIS
    Capture one TLS echo session with dumpcap, export Wireshark/tshark
    before/after keylog evidence for module M6 (R3, R4; supports R6).

.DESCRIPTION
    The TLS echo server must already be running (server.py --tls X --cert valid).
    This script:
      1. checks that the TCP port is open (fails fast, no slow Test-NetConnection);
      2. starts dumpcap on the loopback interface with capture filter "tcp port <Port>";
      3. runs client.py with SSLKEYLOGFILE pointing at captures\tls<v>_keys.log;
      4. stops dumpcap once the client is done;
      5. writes evidence\wireshark\tls<v>_no_keylog.txt  (tshark without keys);
      6. writes evidence\wireshark\tls<v>_with_keylog.txt (tshark with keys,
         decrypted Follow TLS Stream, negotiated version + cipher);
      7. prints a short console summary.

    The repo already tracks the demo captures and key logs of the lab session in
    captures\, and this script overwrites them: run it in a copy to keep them.
    Never commit a key log of real traffic.

    Requires Wireshark 4.x (dumpcap + tshark) and Npcap loopback support.
    Windows PowerShell 5.1 compatible, no external modules.

.PARAMETER Tls
    TLS version to capture, '1.2' or '1.3' (mandatory).

.PARAMETER Port
    TCP port the server listens on (default 8443).

.PARAMETER Hostname
    SNI / certificate hostname passed to client.py (default localhost).

.PARAMETER Ca
    CA bundle used by client.py to verify the server (default certs/ca.crt).

.PARAMETER Message
    Line of text the client sends and expects echoed (default 'Hello TLS').

.PARAMETER Python
    Python launcher. Default: .\.venv\Scripts\python.exe if it exists, else 'py'.

.PARAMETER WiresharkDir
    Directory holding dumpcap.exe / tshark.exe (default 'C:\Program Files\Wireshark').

.PARAMETER Interface
    Capture interface for dumpcap (default '\Device\NPF_Loopback').

.EXAMPLE
    # Official / merged system: server.py + certs/ca.crt on 8443.
    # Terminal A (server):
    .\.venv\Scripts\python.exe server.py --tls 1.3 --cert valid --port 8443
    # Terminal B (capture + client):
    powershell -ExecutionPolicy Bypass -File scripts\capture_tls.ps1 -Tls 1.3

.EXAMPLE
    # TLS 1.2 against the merged system:
    powershell -ExecutionPolicy Bypass -File scripts\capture_tls.ps1 -Tls 1.2

.EXAMPLE
    # Dev fixture (before merge) on port 8643:
    py .dev-certs\dev_server.py --tls 1.2 --cert valid --port 8643
    powershell -ExecutionPolicy Bypass -File scripts\capture_tls.ps1 -Tls 1.2 -Port 8643 -Ca .dev-certs\ca.crt
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('1.2', '1.3')]
    [string]$Tls,

    [int]$Port = 8443,

    [string]$Hostname = 'localhost',

    [string]$Ca = 'certs/ca.crt',

    [string]$Message = 'Hello TLS',

    [string]$Python,

    [string]$WiresharkDir = 'C:\Program Files\Wireshark',

    [string]$Interface = '\Device\NPF_Loopback'
)

$ErrorActionPreference = 'Stop'

# ---------------------------------------------------------------------------
# Locate repo root and remember the caller's directory.
# ---------------------------------------------------------------------------
$Root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $Root

if (-not $Python) {
    if (Test-Path -LiteralPath (Join-Path $Root '.venv\Scripts\python.exe')) {
        $Python = '.\.venv\Scripts\python.exe'
    } else {
        $Python = 'py'
    }
}

$Dumpcap = Join-Path $WiresharkDir 'dumpcap.exe'
$Tshark = Join-Path $WiresharkDir 'tshark.exe'
foreach ($tool in @($Dumpcap, $Tshark)) {
    if (-not (Test-Path -LiteralPath $tool)) {
        Write-Host "[capture] error: tool not found: $tool" -ForegroundColor Red
        exit 2
    }
}

$VTok = $Tls -replace '\.', ''                       # '1.3' -> '13'
$CapturesDir = Join-Path $Root 'captures'
$EvidenceDir = Join-Path $Root 'evidence\wireshark'
$Pcap = Join-Path $CapturesDir "tls$VTok.pcapng"
$Keys = Join-Path $CapturesDir "tls${VTok}_keys.log"
$NoKeyOut = Join-Path $EvidenceDir "tls${VTok}_no_keylog.txt"
$WithKeyOut = Join-Path $EvidenceDir "tls${VTok}_with_keylog.txt"

# ---------------------------------------------------------------------------
# Step 0: fail fast if the server port is not open (TCP connect, 1 s budget).
# ---------------------------------------------------------------------------
function Test-PortOpen {
    param([string]$TargetHost, [int]$TargetPort, [int]$TimeoutMs = 1000)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($TargetHost, $TargetPort, $null, $null)
        if (-not $iar.AsyncWaitHandle.WaitOne($TimeoutMs)) { return $false }
        $client.EndConnect($iar)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

if (-not (Test-PortOpen -TargetHost '127.0.0.1' -TargetPort $Port)) {
    Write-Host "[capture] error: nothing is listening on 127.0.0.1:$Port." -ForegroundColor Red
    Write-Host "[capture] Start the TLS echo server first, e.g.:" -ForegroundColor Yellow
    Write-Host "          .\.venv\Scripts\python.exe server.py --tls $Tls --cert valid --port $Port" -ForegroundColor Yellow
    Write-Host "          (dev fixture: py .dev-certs\dev_server.py --tls $Tls --cert valid --port $Port)" -ForegroundColor Yellow
    exit 2
}

# ---------------------------------------------------------------------------
# Step 1: prepare directories and remove stale files for this version.
# ---------------------------------------------------------------------------
New-Item -ItemType Directory -Force -Path $CapturesDir | Out-Null
New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
Remove-Item -LiteralPath $Keys -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $Pcap -Force -ErrorAction SilentlyContinue

$KeysAbs = Join-Path $CapturesDir "tls${VTok}_keys.log"   # already absolute

# Helper: run tshark and return non-empty output lines.
function Invoke-Tshark {
    param([string[]]$TsharkArgs)
    # PowerShell 5.1 turns native stderr into terminating errors under
    # ErrorActionPreference=Stop; tshark writes harmless notes there.
    $ErrorActionPreference = 'Continue'
    return @(& $Tshark @TsharkArgs 2>$null | Where-Object { $null -ne $_ -and "$_".Trim() -ne '' })
}

# ---------------------------------------------------------------------------
# Step 2: start dumpcap on loopback, wait until it is really capturing.
# ---------------------------------------------------------------------------
Write-Host "[capture] starting dumpcap on $Interface -> $Pcap" -ForegroundColor Cyan
$DumpcapArgs = '-i "{0}" -w "{1}" -f "tcp port {2}" -q' -f $Interface, $Pcap, $Port
$DumpcapProc = Start-Process -FilePath $Dumpcap -ArgumentList $DumpcapArgs -PassThru -WindowStyle Hidden
Start-Sleep -Milliseconds 1500
$DumpcapProc.Refresh()
if ($DumpcapProc.HasExited) {
    Write-Host "[capture] error: dumpcap exited immediately (code $($DumpcapProc.ExitCode))." -ForegroundColor Red
    Write-Host "[capture] Check that Npcap is installed and the loopback interface name is correct." -ForegroundColor Yellow
    exit 3
}
if (-not (Test-Path -LiteralPath $Pcap)) {
    # dumpcap may need a moment to create the file; give it one more try.
    Start-Sleep -Milliseconds 500
}

# ---------------------------------------------------------------------------
# Step 3: run the client with SSLKEYLOGFILE set, always clear it afterwards.
# ---------------------------------------------------------------------------
$env:SSLKEYLOGFILE = $KeysAbs
$ClientExit = 1
# client.py reports failures on stderr; keep them as output, not exceptions.
$ErrorActionPreference = 'Continue'
try {
    Write-Host "[capture] running client: $Python client.py --tls $Tls --port $Port ..." -ForegroundColor Cyan
    & $Python client.py --tls $Tls --port $Port --hostname $Hostname --ca $Ca --message $Message
    $ClientExit = $LASTEXITCODE
} finally {
    Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
}

# ---------------------------------------------------------------------------
# Step 4: let the echo/TCP close settle, then stop dumpcap.
# ---------------------------------------------------------------------------
Start-Sleep -Milliseconds 1000
if (-not $DumpcapProc.HasExited) {
    Stop-Process -Id $DumpcapProc.Id -Force -ErrorAction SilentlyContinue
}
$DumpcapProc.WaitForExit(5000) | Out-Null
Start-Sleep -Milliseconds 300

if (-not (Test-Path -LiteralPath $Pcap)) {
    Write-Host "[capture] error: capture file was not created: $Pcap" -ForegroundColor Red
    exit 3
}
if (-not (Test-Path -LiteralPath $Keys) -or (Get-Item -LiteralPath $Keys).Length -eq 0) {
    Write-Host "[capture] warning: key log is missing or empty: $Keys" -ForegroundColor Yellow
}

# ---------------------------------------------------------------------------
# Step 5: tshark WITHOUT keys -> handshake summary + plaintext visibility.
# ---------------------------------------------------------------------------
Write-Host "[capture] tshark: summary without key log ..." -ForegroundColor Cyan
$BaseFilter = "tcp.port==$Port"
$SummaryFields = @(
    '-e', 'frame.number', '-e', 'frame.time_relative', '-e', 'ip.src', '-e', 'tcp.srcport',
    '-e', 'ip.dst', '-e', 'tcp.dstport', '-e', '_ws.col.Protocol', '-e', '_ws.col.Info'
)

$NoKeyRows = Invoke-Tshark (@('-r', $Pcap, '-o', 'tls.keylog_file:', '-Y', $BaseFilter, '-T', 'fields') + $SummaryFields)

$NoKeyAppData = Invoke-Tshark @('-r', $Pcap, '-o', 'tls.keylog_file:', '-Y', 'tls.app_data', '-T', 'fields', '-e', 'frame.number')
# Hex bytes, because PowerShell 5.1 drops the quotes of a quoted string in a native argument.
$MessageHex = ([Text.Encoding]::UTF8.GetBytes($Message) | ForEach-Object { $_.ToString('x2') }) -join ':'
$NoKeyPlain = Invoke-Tshark @('-r', $Pcap, '-o', 'tls.keylog_file:', '-Y', "tls and frame contains $MessageHex", '-T', 'fields', '-e', 'frame.number')
if ($LASTEXITCODE -ne 0) {
    Write-Host "[capture] FAILED: tshark could not run the plaintext check (exit $LASTEXITCODE)." -ForegroundColor Red
    exit 1
}
$NoKeyHandshakeTypes = Invoke-Tshark @('-r', $Pcap, '-o', 'tls.keylog_file:', '-Y', 'tls.handshake.type', '-T', 'fields', '-e', 'frame.number', '-e', 'tls.handshake.type')

# ---------------------------------------------------------------------------
# Step 6: tshark WITH keys -> decryption, Follow TLS Stream, version + cipher.
# ---------------------------------------------------------------------------
Write-Host "[capture] tshark: decryption with key log ..." -ForegroundColor Cyan
$KeyOpt = "tls.keylog_file:$KeysAbs"

$WithKeyRows = Invoke-Tshark (@('-r', $Pcap, '-o', $KeyOpt, '-Y', $BaseFilter, '-T', 'fields') + $SummaryFields)
$WithKeyHandshake = Invoke-Tshark @(
    '-r', $Pcap, '-o', $KeyOpt, '-Y', 'tls.handshake.type', '-T', 'fields',
    '-e', 'frame.number', '-e', 'ip.src', '-e', 'tcp.srcport', '-e', 'ip.dst', '-e', 'tcp.dstport',
    '-e', 'tls.handshake.type', '-e', '_ws.col.Info'
)
$WithKeyAppData = Invoke-Tshark @(
    '-r', $Pcap, '-o', $KeyOpt, '-Y', 'tls.app_data', '-T', 'fields',
    '-e', 'frame.number', '-e', 'ip.src', '-e', 'tcp.srcport', '-e', 'ip.dst', '-e', 'tcp.dstport', '-e', '_ws.col.Info'
)
$Follow = Invoke-Tshark @('-r', $Pcap, '-o', $KeyOpt, '-q', '-z', 'follow,tls,ascii,0')
$FollowText = ($Follow -join "`n")
$AfterMatches = ([regex]::Matches($FollowText, [regex]::Escape($Message))).Count

# Negotiated version: TLS 1.3 -> supported_versions extension (NOT legacy_version);
# TLS 1.2 -> tls.handshake.version from ServerHello.
$ServerHelloFilter = 'tls.handshake.type==2'
if ($Tls -eq '1.3') {
    $VerField = 'tls.handshake.extensions.supported_version'
} else {
    $VerField = 'tls.handshake.version'
}
$VersionRaw = Invoke-Tshark @('-r', $Pcap, '-o', $KeyOpt, '-Y', $ServerHelloFilter, '-T', 'fields', '-e', $VerField)
$CipherRaw = Invoke-Tshark @('-r', $Pcap, '-o', $KeyOpt, '-Y', $ServerHelloFilter, '-T', 'fields', '-e', 'tls.handshake.ciphersuite')
$VersionStr = ($VersionRaw | Select-Object -First 1)
$CipherStr = ($CipherRaw | Select-Object -First 1)
if (-not $VersionStr) { $VersionStr = '<not found>' }
if (-not $CipherStr) { $CipherStr = '<not found>' }

# ---------------------------------------------------------------------------
# Step 7: write the two evidence text files (committed, no secrets inside).
# ---------------------------------------------------------------------------
$RunHeader = @(
    "Generated by scripts/capture_tls.ps1",
    "TLS requested        : $Tls",
    "Port                 : $Port",
    "Hostname (SNI/verify): $Hostname",
    "CA bundle            : $Ca",
    "Client exit code     : $ClientExit",
    "Capture (local only) : captures\tls$VTok.pcapng",
    "Key log (local only) : captures\tls${VTok}_keys.log",
    "Display filter used  : tcp.port == $Port",
    "Generated (UTC)      : $([DateTime]::UtcNow.ToString('yyyy-MM-dd HH:mm:ss'))",
    ''
)

$NoKeyDoc = New-Object System.Collections.Generic.List[string]
$NoKeyDoc.Add('=== TLS ' + $Tls + ' - capture WITHOUT key log (encrypted view) ===')
foreach ($line in $RunHeader) { $NoKeyDoc.Add($line) }
$NoKeyDoc.Add('--- Handshake / record summary (tshark -o tls.keylog_file: ) ---')
$NoKeyDoc.Add('frame  time_rel  ip.src  sport  ip.dst  dport  protocol  info')
if ($NoKeyRows.Count -eq 0) { $NoKeyDoc.Add('<no frames matched tcp.port==' + $Port + '>') }
foreach ($row in $NoKeyRows) { $NoKeyDoc.Add($row) }
$NoKeyDoc.Add('')
$NoKeyDoc.Add('--- Plaintext visibility check (no keys) ---')
$NoKeyDoc.Add("Application Data records (tls.app_data): $($NoKeyAppData.Count)")
$NoKeyDoc.Add("Frames containing plaintext ""$Message"" (tls and frame contains): $($NoKeyPlain.Count)")
$NoKeyDoc.Add('Handshake message types visible without keys (frame:type):')
if ($NoKeyHandshakeTypes.Count -eq 0) { $NoKeyDoc.Add('  <none>') }
foreach ($row in $NoKeyHandshakeTypes) { $NoKeyDoc.Add('  ' + $row) }
$NoKeyDoc.Add('')
$NoKeyDoc.Add('Note: without the key log the TLS records are encrypted, so no app-data plaintext')
$NoKeyDoc.Add('is visible. For TLS 1.3 the whole encrypted flight (Certificate, CertificateVerify,')
$NoKeyDoc.Add('Finished) after ServerHello is opaque; only ClientHello/ServerHello are readable.')
Set-Content -LiteralPath $NoKeyOut -Value $NoKeyDoc -Encoding UTF8

$WithKeyDoc = New-Object System.Collections.Generic.List[string]
$WithKeyDoc.Add('=== TLS ' + $Tls + ' - capture WITH key log (decrypted view) ===')
foreach ($line in $RunHeader) { $WithKeyDoc.Add($line) }
$WithKeyDoc.Add('--- Negotiated parameters (from ServerHello, decrypted view) ---')
$WithKeyDoc.Add("Version field ($VerField): $VersionStr")
$WithKeyDoc.Add("Cipher suite (tls.handshake.ciphersuite): $CipherStr")
$WithKeyDoc.Add('')
$WithKeyDoc.Add('--- Handshake / record summary (tshark -o tls.keylog_file:<keys>) ---')
$WithKeyDoc.Add('frame  time_rel  ip.src  sport  ip.dst  dport  protocol  info')
if ($WithKeyRows.Count -eq 0) { $WithKeyDoc.Add('<no frames matched tcp.port==' + $Port + '>') }
foreach ($row in $WithKeyRows) { $WithKeyDoc.Add($row) }
$WithKeyDoc.Add('')
$WithKeyDoc.Add('--- Decrypted handshake messages (frame, src, sport, dst, dport, type, info) ---')
if ($WithKeyHandshake.Count -eq 0) { $WithKeyDoc.Add('<none>') }
foreach ($row in $WithKeyHandshake) { $WithKeyDoc.Add($row) }
$WithKeyDoc.Add('')
$WithKeyDoc.Add('--- Decrypted Application Data records ---')
if ($WithKeyAppData.Count -eq 0) { $WithKeyDoc.Add('<none>') }
foreach ($row in $WithKeyAppData) { $WithKeyDoc.Add($row) }
$WithKeyDoc.Add('')
$WithKeyDoc.Add('--- Follow TLS Stream (ascii, stream 0) after decryption ---')
foreach ($line in $Follow) { $WithKeyDoc.Add($line) }
$WithKeyDoc.Add('')
$WithKeyDoc.Add("Occurrences of plaintext ""$Message"" in the decrypted stream: $AfterMatches")
Set-Content -LiteralPath $WithKeyOut -Value $WithKeyDoc -Encoding UTF8

# ---------------------------------------------------------------------------
# Step 8: console summary and exit status.
# ---------------------------------------------------------------------------
$BeforeCount = $NoKeyPlain.Count
Write-Host ''
Write-Host '================ capture_tls.ps1 summary ================' -ForegroundColor Green
Write-Host ("TLS requested      : {0}" -f $Tls)
Write-Host ("Frames captured    : {0}" -f $NoKeyRows.Count)
Write-Host ("Negotiated version : {0}" -f $VersionStr)
Write-Host ("Cipher suite       : {0}" -f $CipherStr)
Write-Host ("Client exit code   : {0}" -f $ClientExit)
Write-Host ("Plaintext before   : {0} frame(s) contain the message (expected 0)" -f $BeforeCount)
Write-Host ("Plaintext after    : {0} occurrence(s) in decrypted Follow TLS Stream" -f $AfterMatches)
Write-Host ("Evidence (no keys) : {0}" -f $NoKeyOut)
Write-Host ("Evidence (keys)    : {0}" -f $WithKeyOut)
Write-Host '========================================================' -ForegroundColor Green

if ($ClientExit -ne 0) {
    Write-Host "[capture] FAILED: client exited with code $ClientExit." -ForegroundColor Red
    exit 1
}
if ($BeforeCount -gt 0) {
    Write-Host "[capture] FAILED: the message '$Message' is readable without the key log." -ForegroundColor Red
    exit 1
}
if ($AfterMatches -lt 1) {
    Write-Host "[capture] FAILED: decryption did not reveal the message '$Message'." -ForegroundColor Red
    Write-Host "[capture] Check that the key log matches this capture and Python supports SSLKEYLOGFILE." -ForegroundColor Yellow
    exit 1
}

Write-Host '[capture] OK: handshake captured and echo decrypted with the key log.' -ForegroundColor Green
exit 0
