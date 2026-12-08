// Twins 启动器：定位自带运行时，隐藏控制台窗口拉起 launch_source.py。
// 由 csc.exe 直接编译，不依赖 .NET SDK 或 PyInstaller。
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class TwinsLauncher
{
    static string QuoteAll(string[] args)
    {
        var parts = new System.Text.StringBuilder();
        foreach (string arg in args)
        {
            if (parts.Length > 0) parts.Append(' ');
            if (arg.Length > 0 && arg.IndexOfAny(new[] { ' ', '\t', '"' }) < 0)
            {
                parts.Append(arg);
            }
            else
            {
                parts.Append('"').Append(arg.Replace("\"", "\\\"")).Append('"');
            }
        }
        return parts.ToString();
    }

    [STAThread]
    static int Main(string[] rawArgs)
    {
        string dir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        string python = Path.Combine(dir, @"runtime\python.exe");
        string entry = Path.Combine(dir, "launch_source.py");

        if (!File.Exists(python) || !File.Exists(entry))
        {
            MessageBox.Show(
                "缺少运行时或主程序。\r\n\r\n请确认安装完整，或重新运行 Twins 安装包。",
                "Twins 无法启动", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 2;
        }

        var info = new ProcessStartInfo
        {
            FileName = python,
            WorkingDirectory = dir,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            RedirectStandardInput = true,
            Arguments = "-I -X utf8 -u -B launch_source.py " + QuoteAll(rawArgs),
        };

        try
        {
            using (var child = Process.Start(info))
            {
                if (child == null) return 3;
                // 管道必须有消费者，否则子进程写满缓冲会阻塞。
                child.OutputDataReceived += delegate { };
                child.ErrorDataReceived += delegate { };
                child.BeginOutputReadLine();
                child.BeginErrorReadLine();
                try { child.StandardInput.Close(); } catch { }
                child.WaitForExit();
                return child.ExitCode;
            }
        }
        catch (Exception error)
        {
            MessageBox.Show("启动失败：" + error.Message, "Twins", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
