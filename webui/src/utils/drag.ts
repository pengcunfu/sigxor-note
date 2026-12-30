/** 文件树拖拽到终端等目标时使用的自定义 MIME 与载荷格式。 */

export const FILE_TREE_DRAG_MIME = 'application/x-sigxornote-entry'

export interface FileTreeDragPayload {
  /** 所属工作区 Id */
  workspaceId: string
  /** 工作区内的相对路径（正斜杠） */
  path: string
  name: string
  isDir: boolean
}
