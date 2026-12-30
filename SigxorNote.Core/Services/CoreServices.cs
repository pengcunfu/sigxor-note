using SigxorNote.Core.Ai.Models;
using SigxorNote.Core.Ai.Services;
using SigxorNote.Core.Documents.Services;
using SigxorNote.Core.Files.Services;
using SigxorNote.Core.Search.Services;
using SigxorNote.Core.Session.Services;
using SigxorNote.Core.Settings.Services;
using SigxorNote.Core.Sync.Services;
using SigxorNote.Core.Workspaces.Models;
using SigxorNote.Core.Workspaces.Services;

namespace SigxorNote.Core.Services;

/// <summary>进程内服务定位器（与燧岚其它项目相同风格，无 DI 容器）。</summary>
public static class CoreServices
{
    public static WorkspaceService Workspaces { get; private set; } = null!;
    public static DocumentService Documents { get; private set; } = null!;
    public static WorkspaceSearchService Search { get; private set; } = null!;
    public static FileWatcherService Watchers { get; private set; } = null!;
    public static SettingsService Settings { get; private set; } = null!;
    public static SessionStore Session { get; private set; } = null!;
    public static WindowStateStore WindowStates { get; private set; } = null!;
    public static SyncService Sync { get; private set; } = null!;
    public static AiAgentService Ai { get; private set; } = null!;

    public static void Initialize()
    {
        AppPaths.EnsureDirectories();
        Workspaces = new WorkspaceService();
        Documents = new DocumentService();
        Search = new WorkspaceSearchService();
        Watchers = new FileWatcherService();
        Settings = new SettingsService();
        Session = new SessionStore();
        WindowStates = new WindowStateStore();
        Sync = new SyncService();
        Ai = new AiAgentService(resolveWorkspace: ResolveAiWorkspace);
    }

    private static AiWorkspace? ResolveAiWorkspace(string workspaceId)
    {
        Workspace? workspace = Workspaces.Get(workspaceId);
        if (workspace is null || !Directory.Exists(workspace.Path))
            return null;
        return new AiWorkspace(workspace.Id, workspace.Name, workspace.Path);
    }

    public static void Shutdown()
    {
        try { Ai?.Dispose(); } catch { }
        try { Watchers?.Dispose(); } catch { }
        try { Sync?.Dispose(); } catch { }
    }
}
