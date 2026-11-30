param([switch]$Offline)
$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$buildCommit = & py -3.13 "$project/release_rules.py" --repo $project
if ($LASTEXITCODE -ne 0) { throw 'Csak tiszta Git-munkafából készíthető kiadás.' }
$arguments = @('-p', $project, 'testReleaseUnitTest', 'lintRelease', 'assembleRelease', '--no-watch-fs', '--max-workers=2', '--console=plain')
if ($Offline) { $arguments += '--offline' }
& "$project/gradlew.bat" @arguments
if ($LASTEXITCODE -ne 0) { throw 'A release build vagy a tesztek sikertelenek.' }
$gradleText = Get-Content -LiteralPath "$project/app/build.gradle" -Raw
$releaseVersion = [regex]::Match($gradleText, "versionName '([^']+)'").Groups[1].Value
$releaseCode = [regex]::Match($gradleText, 'versionCode ([0-9]+)').Groups[1].Value
$apk = "$project/app/build/outputs/apk/release/app-release.apk"
$sizePolicy = Get-Content -LiteralPath "$project/app/src/main/java/hu/synostream/android/ApkSizePolicy.java" -Raw
$maxApkMiB = [int]([regex]::Match($sizePolicy, 'MAX_MIB=(\d+)').Groups[1].Value)
if ($maxApkMiB -le 0) { throw 'Missing APK size policy' }
if ((Get-Item -LiteralPath $apk).Length -gt ($maxApkMiB * 1MB)) { Write-Warning "Az APK nagyobb $maxApkMiB MiB-nál." }

py -3.13 "$project/verify_release.py" $apk --version $releaseVersion --version-code $releaseCode
if ($LASTEXITCODE -ne 0) { throw 'Az APK nem felel meg a terjesztési ellenőrzésnek; nem publikálható.' }
Write-Output "Ellenőrzött release APK: $apk"

py -3.13 "$project/record_build.py" --repo $project --commit $buildCommit --apk $apk --version $releaseVersion --code $releaseCode --out "$project/app/build/outputs/apk/release/build-provenance.json"
if ($LASTEXITCODE -ne 0) { throw 'A fordítás eredete nem igazolható.' }
