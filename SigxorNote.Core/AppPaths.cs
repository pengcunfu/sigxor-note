namespace SigxorNote.Core;

/// <summary>
/// 数据目录约定：用户数据在 文档\FNSoftware\SigxorNote，缓存/日志在 AppData 子目录。
/// 测试或便携场景可用环境变量 SIGXORNOTE_DATA_DIR 覆盖。
/// 首次启动时把改名前的旧数据目录（SigNote、更早的 SuiLanNote）只读导入到新目录，不修改、不删除旧目录。
/// </summary>
public static class AppPaths
{
    public const string VendorName = "FNSoftware";
    public const string ProductName = "SigxorNote";

    /// <summary>改名前的旧数据目录名（文档\FNSoftware 下，新 → 旧）。</summary>
    public static readonly string[] LegacyProductNames = ["SigNote", "SuiLanNote"];

    /// <summary>完成旧数据只读导入后写入新目录的标记文件，保证导入幂等。</summary>
    public const string LegacyImportMarkerName = ".legacy-imported";

    public static string UserDataDirectory
    {
        get
        {
            string? custom = Environment.GetEnvironmentVariable("SIGXORNOTE_DATA_DIR");
            if (!string.IsNullOrWhiteSpace(custom))
                return Path.GetFullPath(custom.Trim());
            string documents = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
            string current = Path.Combine(documents, VendorName, ProductName);
            ImportLegacyDirectories(documents, current, LegacyProductNames);
            return current;
        }
    }

    /// <summary>
    /// 把 documentsDirectory\FNSoftware 下的旧数据目录只读复制到 targetDirectory（不修改、不删除旧目录）。
    /// 已导入过（存在标记文件）时直接返回；单文件已存在则跳过，可重复执行；失败不抛异常，下次启动重试。
    /// 返回本次是否执行了导入。
    /// </summary>
    public static bool ImportLegacyDirectories(
        string documentsDirectory,
        string targetDirectory,
        params string[] legacyProductNames)
    {
        try
        {
            string marker = Path.Combine(targetDirectory, LegacyImportMarkerName);
            if (File.Exists(marker))
                return false;

            List<string> sources = [];
            foreach (string name in legacyProductNames)
            {
                if (string.IsNullOrWhiteSpace(name))
                    continue;
                string legacy = Path.Combine(documentsDirectory, VendorName, name);
                if (Directory.Exists(legacy))
                    sources.Add(legacy);
            }
            if (sources.Count == 0)
                return false;

            Directory.CreateDirectory(targetDirectory);
            foreach (string source in sources)
            {
                CopyReadOnly(source, targetDirectory, "");
                RewriteWorkspacePaths(targetDirectory, source);
            }
            File.WriteAllText(marker, string.Join(Environment.NewLine, sources));
            return true;
        }
        catch
        {
            // 旧目录被占用 / 权限不足等情况不阻塞启动，下次再试
            return false;
        }
    }

    private static void CopyReadOnly(string sourceDir, string targetDir, string relativePath)
    {
        Directory.CreateDirectory(targetDir);
        foreach (string file in Directory.EnumerateFiles(sourceDir))
        {
            string dest = Path.Combine(targetDir, Path.GetFileName(file));
            if (File.Exists(dest))
                continue;
            try
            {
                File.Copy(file, dest, overwrite: false);
            }
            catch (IOException)
            {
                // 单个文件复制失败不影响其它文件，下次启动重试
            }
            catch (UnauthorizedAccessException)
            {
                // 同上
            }
        }

        foreach (string dir in Directory.EnumerateDirectories(sourceDir))
        {
            string name = Path.GetFileName(dir);
            string childRelative = relativePath.Length == 0 ? name : Path.Combine(relativePath, name);
            if (IsRebuildableCache(childRelative))
                continue;
            try
            {
                if ((File.GetAttributes(dir) & FileAttributes.ReparsePoint) != 0)
                    continue;
            }
            catch
            {
                continue;
            }
            CopyReadOnly(dir, Path.Combine(targetDir, name), childRelative);
        }
    }

    /// <summary>WebView2 与 WebShell 解压缓存可重建，不随旧数据导入。</summary>
    private static bool IsRebuildableCache(string relativePath)
    {
        string webView2 = Path.Combine("AppData", "WebView2");
        string webShell = Path.Combine("AppData", "WebShell");
        return string.Equals(relativePath, webView2, StringComparison.OrdinalIgnoreCase)
            || string.Equals(relativePath, webShell, StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>workspaces.json 里登记的工作区路径指向旧数据目录时，改写为新目录下的 Workspaces。</summary>
    private static void RewriteWorkspacePaths(string targetDirectory, string legacyDirectory)
    {
        try
        {
            string workspacesFile = Path.Combine(targetDirectory, "workspaces.json");
            if (!File.Exists(workspacesFile))
                return;
            string text = File.ReadAllText(workspacesFile);
            string oldJson = Path.Combine(legacyDirectory, "Workspaces").Replace("\\", "\\\\");
            string newJson = Path.Combine(targetDirectory, "Workspaces").Replace("\\", "\\\\");
            if (text.IndexOf(oldJson, StringComparison.OrdinalIgnoreCase) < 0)
                return;
            File.WriteAllText(workspacesFile, text.Replace(oldJson, newJson, StringComparison.OrdinalIgnoreCase));
        }
        catch
        {
            // 改写失败不影响导入，下次启动重试
        }
    }

    public static string LocalDataDirectory => Path.Combine(UserDataDirectory, "AppData");

    /// <summary>工作区根目录：所有笔记工作区都创建在这里，避免用户误删或移动本地文件夹。</summary>
    public static string WorkspacesDirectory => Path.Combine(UserDataDirectory, "Workspaces");

    public static string WorkspacesFile => Path.Combine(UserDataDirectory, "workspaces.json");

    /// <summary>工作区自定义封面图片目录。</summary>
    public static string WorkspaceCoversDirectory => Path.Combine(UserDataDirectory, "workspace-covers");

    public static string SettingsFile => Path.Combine(UserDataDirectory, "settings.json");

    public static string SessionFile => Path.Combine(UserDataDirectory, "session.json");

    public static string WindowStateFile => Path.Combine(UserDataDirectory, "window.json");

    public static string SyncFile => Path.Combine(UserDataDirectory, "sync.json");

    /// <summary>AI 助手配置（服务商、接口地址、API Key、模型），仅保存在本地。</summary>
    public static string AiConfigFile => Path.Combine(UserDataDirectory, "ai.json");

    /// <summary>AI 助手按工作区保存的对话历史。</summary>
    public static string AiChatsDirectory => Path.Combine(LocalDataDirectory, "ai-chats");

    public static string LogDirectory => Path.Combine(LocalDataDirectory, "logs");

    public static void EnsureDirectories()
    {
        Directory.CreateDirectory(UserDataDirectory);
        Directory.CreateDirectory(LocalDataDirectory);
        Directory.CreateDirectory(WorkspacesDirectory);
        Directory.CreateDirectory(WorkspaceCoversDirectory);
        Directory.CreateDirectory(AiChatsDirectory);
        Directory.CreateDirectory(LogDirectory);
    }
}
