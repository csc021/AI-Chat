@echo off
@rem Gradle wrapper script - uses local Gradle installation
@rem Set local scope for the variables with windows NT shell
if "%OS%"=="Windows_NT" setlocal

set DIRNAME=%~dp0
if "%DIRNAME%"=="" set DIRNAME=.

set GRADLE_HOME=D:\gradle-8.5
if not exist "%GRADLE_HOME%\bin\gradle.bat" (
    echo GRADLE_HOME not found at %GRADLE_HOME%
    echo Falling back to wrapper download...
    set GRADLE_OPTS=-Dorg.gradle.appname=%~n0
    "%JAVA_HOME%\bin\java.exe" %GRADLE_OPTS% -classpath "%DIRNAME%\gradle\wrapper\gradle-wrapper.jar" org.gradle.wrapper.GradleWrapperMain %*
    exit /b %ERRORLEVEL%
)

"%GRADLE_HOME%\bin\gradle.bat" %*
