@echo off
title Nexora Commerce - http://127.0.0.1:8000
cd /d "%~dp0"
set "PHP=%LOCALAPPDATA%\Microsoft\WinGet\Packages\PHP.PHP.8.4_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe"
if not exist "%PHP%" (
  echo PHP 8.4 was not found at "%PHP%".
  pause
  exit /b 1
)
for %%I in ("%PHP%") do set "PHPDIR=%%~dpI"

rem Local speed: no debug toolbar on every request (it adds ~1 s per request)
set "DEBUGBAR_ENABLED=false"

echo Clearing page cache...
"%PHP%" artisan responsecache:clear
"%PHP%" artisan optimize:clear
echo Caching config and views for speed...
"%PHP%" artisan config:cache
"%PHP%" artisan view:cache

rem Pre-built product thumbnails live in public\cache (tools\nexora-static-thumbs.py)
start "" http://127.0.0.1:8000
echo.
echo Nexora is running at http://127.0.0.1:8000  (close this window to stop it)
rem Same server as "artisan serve", started directly so OPcache can be switched on
cd public
"%PHP%" -d extension_dir="%PHPDIR%ext" -d zend_extension=opcache -d opcache.enable_cli=1 -d opcache.validate_timestamps=1 -d opcache.revalidate_freq=2 -S 127.0.0.1:8000 ..\vendor\laravel\framework\src\Illuminate\Foundation\resources\server.php
pause
