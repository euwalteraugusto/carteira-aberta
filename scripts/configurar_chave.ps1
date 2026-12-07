<#
.SYNOPSIS
  Grava uma chave no arquivo .env (e, opcionalmente, como segredo do GitHub) sem mostrá-la na tela.

.EXAMPLE
  .\scripts\configurar_chave.ps1 -Nome LLM_API_KEY -GitHub
  .\scripts\configurar_chave.ps1 -Nome LANGFUSE_SECRET_KEY

.NOTES
  O valor é lido de forma oculta (Read-Host -AsSecureString). O .env é ignorado pelo Git.
#>
param(
    [Parameter(Mandatory = $true)][string]$Nome,
    [switch]$GitHub
)

$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $raiz ".env"
if (-not (Test-Path $envPath)) { Copy-Item (Join-Path $raiz ".env.example") $envPath }

$seguro = Read-Host "Cole o valor de $Nome (não aparece na tela) e tecle Enter" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($seguro)
try { $valor = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr).Trim() }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
if ([string]::IsNullOrWhiteSpace($valor)) { throw "Valor vazio. Nada foi gravado." }

$padrao = "^" + [regex]::Escape($Nome) + "="
$achou = $false
$novas = foreach ($linha in (Get-Content $envPath)) {
    if ($linha -match $padrao) { $achou = $true; "$Nome=$valor" } else { $linha }
}
if (-not $achou) { $novas = @($novas) + "$Nome=$valor" }
[IO.File]::WriteAllLines($envPath, [string[]]$novas, (New-Object Text.UTF8Encoding $false))
Write-Host "OK: $Nome gravado em .env"

if ($GitHub) {
    $valor | gh secret set $Nome --repo euwalteraugusto/trusted-analytics-agent
    Write-Host "OK: segredo $Nome atualizado no GitHub"
}
