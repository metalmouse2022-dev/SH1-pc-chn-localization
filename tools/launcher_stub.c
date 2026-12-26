#define UNICODE
#define _UNICODE
#include <windows.h>

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, LPWSTR lpCmdLine, int nShow)
{
    WCHAR exePath[MAX_PATH];
    WCHAR appDir[MAX_PATH];
    WCHAR targetExe[MAX_PATH];
    WCHAR cmdLine[MAX_PATH + 512];
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    DWORD len;
    WCHAR* slash;

    (void)hInst;
    (void)hPrev;
    (void)nShow;

    len = GetModuleFileNameW(NULL, exePath, MAX_PATH);
    if (len == 0 || len >= MAX_PATH)
        return 1;

    slash = wcsrchr(exePath, L'\\');
    if (!slash)
        return 1;
    *slash = L'\0';

    wsprintfW(appDir, L"%s\\app", exePath);
    wsprintfW(targetExe, L"%s\\SilentHillPC.exe", appDir);

    if (GetFileAttributesW(targetExe) == INVALID_FILE_ATTRIBUTES)
    {
        MessageBoxW(NULL,
                    L"未找到 app\\SilentHillPC.exe，请保持根目录 SilentHill.exe 与 app 文件夹在同一目录下。",
                    L"寂静岭 简体中文版",
                    MB_ICONERROR | MB_OK);
        return 1;
    }

    SetDllDirectoryW(appDir);
    if (lpCmdLine && lpCmdLine[0])
        wsprintfW(cmdLine, L"\"%s\" %s", targetExe, lpCmdLine);
    else
        wsprintfW(cmdLine, L"\"%s\"", targetExe);

    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));

    if (!CreateProcessW(targetExe, cmdLine, NULL, NULL, FALSE, 0, NULL, appDir, &si, &pi))
    {
        MessageBoxW(NULL, L"启动 app\\SilentHillPC.exe 失败。", L"寂静岭 简体中文版", MB_ICONERROR | MB_OK);
        return 1;
    }

    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
