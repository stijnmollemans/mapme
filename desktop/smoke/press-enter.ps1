# Presses Enter in the window of a process, bringing it to the front first if needed.
param([int]$ProcessId)
Add-Type -Name User32 -Namespace Smoke -MemberDefinition @'
[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr window);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr window, int command);
[DllImport("user32.dll")] public static extern void keybd_event(byte key, byte scan, uint flags, UIntPtr extra);
[DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr window, System.Text.StringBuilder text, int size);
'@
$none = [UIntPtr]::Zero
$window = (Get-Process -Id $ProcessId).MainWindowHandle
if ([Smoke.User32]::GetForegroundWindow() -ne $window) {
  $title = New-Object System.Text.StringBuilder 200
  [void][Smoke.User32]::GetWindowText([Smoke.User32]::GetForegroundWindow(), $title, 200)
  Write-Host "     in front was: '$title'"
  # Windows only lets a program that just got input change the front window: Esc counts as that.
  [Smoke.User32]::keybd_event(0x1B, 0, 0, $none); [Smoke.User32]::keybd_event(0x1B, 0, 2, $none)
  [void][Smoke.User32]::ShowWindow($window, 6) # minimise
  [void][Smoke.User32]::ShowWindow($window, 9) # restore
  [void][Smoke.User32]::SetForegroundWindow($window)
  Start-Sleep -Milliseconds 700
}
[Smoke.User32]::keybd_event(0x0D, 0, 0, $none); [Smoke.User32]::keybd_event(0x0D, 0, 2, $none)
