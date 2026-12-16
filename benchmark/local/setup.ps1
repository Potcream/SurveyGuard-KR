$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force .tmp | Out-Null
$zip = '.tmp/llama.zip'
if (!(Test-Path $zip)) {
    curl.exe -fsSL -o $zip https://github.com/ggml-org/llama.cpp/releases/download/b13331/llama-b13331-bin-win-cpu-x64.zip
    if ($LASTEXITCODE) { throw 'download failed' }
}
if ((Get-FileHash $zip).Hash -ne '0bd6766ed70482cdc66a5cf51353df63129fdf85d85e963289ad05fcf413ff2f') {
    throw 'llama.cpp SHA256 mismatch'
}
Expand-Archive $zip .tmp/bin -Force
