const ppro = require("premierepro");

let nodeFs = null;
let nodePath = null;

try {
  nodeFs = require("fs");
  nodePath = require("path");
} catch (_ignored) {
}

const state = {
  projectName: "Nao detectado",
  importedFiles: 0,
  createdBins: 0,
  errors: [],
  warnings: [],
  busy: false
};

const refs = {
  logBody: null,
  projectName: null,
  imported: null,
  bins: null,
  errors: null,
  btnDetect: null,
  btnRun: null,
  btnClear: null,
  btnCopyLog: null
};

const TOP_LEVEL_FOLDERS = ["FOOTAGE", "AUDIO", "THUMB"];

function initializeUi() {
  refs.logBody = document.getElementById("plugin-body");
  refs.projectName = document.getElementById("project-name");
  refs.imported = document.getElementById("imported-count");
  refs.bins = document.getElementById("bins-count");
  refs.errors = document.getElementById("errors-count");
  refs.btnDetect = document.getElementById("btnDetect");
  refs.btnRun = document.getElementById("btnRun");
  refs.btnClear = document.getElementById("btnClear");
  refs.btnCopyLog = document.getElementById("btnCopyLog");

  bindAction(refs.btnDetect, detectProjectAction);
  bindAction(refs.btnRun, runImportAction);
  bindAction(refs.btnClear, clearLog);
  bindAction(refs.btnCopyLog, copyLogToClipboard);

  renderState();
  log("Plugin carregado. Clique em 'Detectar projeto'.", "info");
}

function bindAction(element, handler) {
  if (!element || !handler) {
    return;
  }

  if (element.dataset && element.dataset.apBound === "1") {
    return;
  }

  const invoke = () => {
    Promise.resolve(handler()).catch((err) => {
      const message = err && err.message ? err.message : String(err);
      state.errors.push(message);
      renderState();
      log(message, "error");
    });
  };

  element.addEventListener("click", invoke);
  element.onclick = invoke;

  if (element.dataset) {
    element.dataset.apBound = "1";
  }
}

function renderState() {
  refs.projectName.textContent = state.projectName;
  refs.imported.textContent = String(state.importedFiles);
  refs.bins.textContent = String(state.createdBins);
  refs.errors.textContent = String(state.errors.length);
  refs.btnDetect.disabled = state.busy;
  refs.btnRun.disabled = state.busy;
}

function resetStats() {
  state.importedFiles = 0;
  state.createdBins = 0;
  state.errors = [];
  state.warnings = [];
  renderState();
}

function clearLog() {
  refs.logBody.innerHTML = "";
}

function log(message, level) {
  const cls = level === "error" ? "log-error" : level === "warn" ? "log-warn" : "log-info";
  const line = document.createElement("p");
  line.className = `log-line ${cls}`;
  line.textContent = message;
  refs.logBody.appendChild(line);
  refs.logBody.scrollTop = refs.logBody.scrollHeight;
}

function withBusy(asyncFn) {
  return async () => {
    if (state.busy) {
      return;
    }
    state.busy = true;
    renderState();
    try {
      await asyncFn();
    } finally {
      state.busy = false;
      renderState();
    }
  };
}

function normalizePath(inputPath) {
  if (!inputPath) {
    return "";
  }

  let normalized = String(inputPath).replace(/\\/g, "/");

  // Strip Windows extended-length path prefix: \\?\\ -> //?/ after backslash->slash
  normalized = normalized.replace(/^\/+\?\//, "");
  // Also handle unc extended prefix //./ 
  normalized = normalized.replace(/^\/+\.\//,  "");

  const m = normalized.match(/^\/mnt\/([a-zA-Z])\/(.*)$/);
  if (m && m.length >= 3) {
    normalized = `${m[1].toUpperCase()}:/${m[2]}`;
  }

  normalized = normalized.replace(/\/+/g, "/");
  return normalized;
}

function pathBasename(pathValue) {
  const normalized = normalizePath(pathValue);
  const parts = normalized.split("/");
  return parts[parts.length - 1] || "";
}

function pathDirname(pathValue) {
  const normalized = normalizePath(pathValue);
  const index = normalized.lastIndexOf("/");
  if (index <= 0) {
    return normalized;
  }
  return normalized.slice(0, index);
}

function joinPath(basePath, childName) {
  const base = normalizePath(basePath).replace(/\/$/, "");
  return `${base}/${childName}`;
}

function parentPath(pathValue) {
  const normalized = normalizePath(pathValue).replace(/\/$/, "");
  const index = normalized.lastIndexOf("/");
  if (index <= 0) {
    return null;
  }
  return normalized.slice(0, index);
}

function isHiddenName(name) {
  return Boolean(name) && name.charAt(0) === ".";
}

function isLikelyValidMediaFile(fileName) {
  if (!fileName || isHiddenName(fileName)) {
    return false;
  }

  const lowerName = fileName.toLowerCase();
  if (lowerName === "thumbs.db" || lowerName === ".ds_store") {
    return false;
  }
  if (lowerName.match(/\.(tmp|part|crdownload)$/)) {
    return false;
  }
  return true;
}

function isPromise(value) {
  return Boolean(value) && typeof value.then === "function";
}

async function maybeAwait(value) {
  return isPromise(value) ? await value : value;
}

function withTimeout(promiseLike, ms, message) {
  return new Promise((resolve, reject) => {
    let finished = false;
    const timer = setTimeout(() => {
      if (!finished) {
        finished = true;
        reject(new Error(message || "Operacao excedeu o tempo limite."));
      }
    }, ms);

    Promise.resolve(promiseLike)
      .then((value) => {
        if (!finished) {
          finished = true;
          clearTimeout(timer);
          resolve(value);
        }
      })
      .catch((err) => {
        if (!finished) {
          finished = true;
          clearTimeout(timer);
          reject(err);
        }
      });
  });
}

async function getActiveProjectSafe() {
  if (!ppro || !ppro.Project || typeof ppro.Project.getActiveProject !== "function") {
    throw new Error("API Project.getActiveProject indisponivel.");
  }

  const project = await withTimeout(
    ppro.Project.getActiveProject(),
    5000,
    "Timeout ao consultar projeto ativo no Premiere."
  );
  if (!project) {
    throw new Error("Nenhum projeto ativo encontrado no Premiere.");
  }
  return project;
}

async function getProjectPath(project) {
  const candidates = [
    () => project.path,
    () => (typeof project.getPath === "function" ? project.getPath() : null),
    () => (typeof project.getProjectPath === "function" ? project.getProjectPath() : null)
  ];

  for (let i = 0; i < candidates.length; i += 1) {
    try {
      const value = await maybeAwait(candidates[i]());
      if (value && String(value).trim().length > 0) {
        return normalizePath(String(value));
      }
    } catch (_ignored) {
    }
  }
  return null;
}

async function getRootItem(project) {
  const candidates = [
    () => project.rootItem,
    () => (typeof project.getRootItem === "function" ? project.getRootItem() : null),
    () => (typeof project.getProjectItem === "function" ? project.getProjectItem() : null)
  ];

  for (let i = 0; i < candidates.length; i += 1) {
    try {
      const value = await maybeAwait(candidates[i]());
      if (value) {
        return value;
      }
    } catch (_ignored) {
    }
  }
  return null;
}

async function getChildren(item) {
  if (!item) {
    return [];
  }

  // UXP Premiere API: getItems() is the correct method
  if (typeof item.getItems === "function") {
    try {
      const items = await maybeAwait(item.getItems());
      if (items) {
        if (Array.isArray(items)) {
          return items;
        }
        if (typeof items.numItems === "number") {
          const buffer = [];
          for (let i = 0; i < items.numItems; i += 1) {
            buffer.push(items[i]);
          }
          return buffer;
        }
      }
    } catch (_ignored) {
    }
  }

  // Fallback: legacy .children property
  if (!item.children) {
    return [];
  }
  const children = await maybeAwait(item.children);
  if (!children) {
    return [];
  }
  if (Array.isArray(children)) {
    return children;
  }
  if (typeof children.numItems === "number") {
    const buffer = [];
    for (let i = 0; i < children.numItems; i += 1) {
      buffer.push(children[i]);
    }
    return buffer;
  }
  return [];
}

function isBinItem(item) {
  if (!item) {
    return false;
  }
  // UXP API: bins expose createBinAction
  if (typeof item.createBinAction === "function") {
    return true;
  }
  // FolderItem.cast returns non-null for bins/folders
  if (ppro.FolderItem && typeof ppro.FolderItem.cast === "function") {
    try {
      if (ppro.FolderItem.cast(item) !== null) {
        return true;
      }
    } catch (_ignored) {
    }
  }
  if (item.type === "BIN" || item.type === "bin") {
    return true;
  }
  if (typeof item.type === "number" && ppro.ProjectItemType && item.type === ppro.ProjectItemType.BIN) {
    return true;
  }
  if (typeof item.createBin === "function") {
    return true;
  }
  return false;
}

async function findBinByName(parentBin, binName) {
  const children = await getChildren(parentBin);
  for (let i = 0; i < children.length; i += 1) {
    const child = children[i];
    if (child && child.name === binName && isBinItem(child)) {
      return child;
    }
  }
  return null;
}

async function executeAction(action, label, project) {
  const actionLabel = label || "Autoprproj action";

  // Official UXP pattern: project.lockedAccess + project.executeTransaction
  if (project && typeof project.lockedAccess === "function" && typeof project.executeTransaction === "function") {
    let success = false;
    project.lockedAccess(() => {
      success = project.executeTransaction((compoundAction) => {
        compoundAction.addAction(action);
      }, actionLabel);
    });
    return success;
  }

  // Fallback: executeTransaction without lockedAccess
  if (project && typeof project.executeTransaction === "function") {
    return project.executeTransaction((compoundAction) => {
      compoundAction.addAction(action);
    }, actionLabel);
  }

  // Last resort: direct execute
  if (action && typeof action.execute === "function") {
    await maybeAwait(action.execute());
    return true;
  }

  throw new Error("Nenhum mecanismo de execucao de action encontrado.");
}

function asFolderBin(item) {
  if (!item) {
    return null;
  }
  if (typeof item.createBinAction === "function" || typeof item.createBin === "function") {
    return item;
  }
  if (ppro.FolderItem && typeof ppro.FolderItem.cast === "function") {
    try {
      return ppro.FolderItem.cast(item);
    } catch (_ignored) {
    }
  }
  return null;
}

async function createBin(parentBin, binName, project) {
  if (!parentBin) {
    throw new Error(`parentBin nulo ao tentar criar bin '${binName}'.`);
  }

  const parentFolder = asFolderBin(parentBin);
  if (!parentFolder) {
    throw new Error(`createBinAction indisponivel no parentBin para bin '${binName}'.`);
  }

  if (typeof parentFolder.createBinAction === "function") {
    const action = parentFolder.createBinAction(binName, true);
    await executeAction(action, `Criar bin: ${binName}`, project);
  } else if (typeof parentFolder.createBin === "function") {
    await maybeAwait(parentFolder.createBin(binName));
  } else {
    throw new Error(`Nao foi possivel criar bin '${binName}' com a API atual.`);
  }

  // Find the newly created bin by name
  const children = await getChildren(parentFolder);
  for (let i = 0; i < children.length; i += 1) {
    const child = children[i];
    if (child && child.name === binName && isBinItem(child)) {
      state.createdBins += 1;
      renderState();
      return child;
    }
  }

  throw new Error(`Bin '${binName}' criado mas nao localizado apos execucao.`);
}

async function getOrCreateBin(parentBin, binName, project) {
  const existing = await findBinByName(parentBin, binName);
  if (existing) {
    return existing;
  }
  return createBin(parentBin, binName, project);
}

async function getMediaPathFromItem(projectItem) {
  const getters = [
    () => (typeof projectItem.getMediaPath === "function" ? projectItem.getMediaPath() : null),
    () => projectItem.mediaPath,
    () => projectItem.path
  ];

  for (let i = 0; i < getters.length; i += 1) {
    try {
      const value = await maybeAwait(getters[i]());
      if (value && String(value).length > 0) {
        return normalizePath(String(value));
      }
    } catch (_ignored) {
    }
  }
  return "";
}

async function fileAlreadyImported(targetBin, filePath) {
  const target = normalizePath(filePath).toLowerCase();
  const children = await getChildren(targetBin);

  for (let i = 0; i < children.length; i += 1) {
    const child = children[i];
    if (!child || isBinItem(child)) {
      continue;
    }

    const mediaPath = (await getMediaPathFromItem(child)).toLowerCase();
    if (mediaPath && mediaPath === target) {
      return true;
    }
  }
  return false;
}

function toFileUrl(pathValue) {
  let normalized = normalizePath(pathValue);
  if (/^[a-zA-Z]:\//.test(normalized)) {
    return `file:///${normalized}`;
  }
  return `file://${normalized}`;
}

function fromNodeDirent(basePath, dirent) {
  const fullPath = normalizePath(nodePath.join(basePath, dirent.name));
  return {
    name: dirent.name,
    path: fullPath,
    isFile: typeof dirent.isFile === "function" ? dirent.isFile() : false,
    isFolder: typeof dirent.isDirectory === "function" ? dirent.isDirectory() : false
  };
}

async function readFolderEntries(folderPath) {
  const normalized = normalizePath(folderPath);

  try {
    const localFileSystem = require("uxp").storage.localFileSystem;
    const folderEntry = await localFileSystem.getEntryWithUrl(toFileUrl(normalized));
    const entries = await folderEntry.getEntries();
    return entries.map((entry) => ({
      name: entry.name,
      path: normalizePath(entry.nativePath || joinPath(normalized, entry.name)),
      isFile: Boolean(entry.isFile),
      isFolder: Boolean(entry.isFolder)
    }));
  } catch (_err) {
    return [];
  }
}

async function folderExists(folderPath) {
  const entries = await readFolderEntries(folderPath);
  return entries.length > 0 || await existsDirect(folderPath);
}

async function existsDirect(pathValue) {
  const normalized = normalizePath(pathValue);
  try {
    const localFileSystem = require("uxp").storage.localFileSystem;
    const entry = await localFileSystem.getEntryWithUrl(toFileUrl(normalized));
    return Boolean(entry);
  } catch (_ignored) {
    return false;
  }
}

async function listFilesOnly(folderPath) {
  const entries = await readFolderEntries(folderPath);
  return entries.filter((entry) => entry.isFile && isLikelyValidMediaFile(entry.name));
}

async function listFoldersOnly(folderPath) {
  const entries = await readFolderEntries(folderPath);
  return entries.filter((entry) => entry.isFolder && !isHiddenName(entry.name));
}

async function importFileToBin(project, filePath, targetBin) {
  const operations = [
    () => project.importFiles([filePath], false, targetBin, false),
    () => project.importFiles([filePath], false, targetBin),
    () => ppro.Project.importFiles([filePath], false, targetBin, false)
  ];

  for (let i = 0; i < operations.length; i += 1) {
    try {
      const result = await maybeAwait(operations[i]());
      if (result !== false) {
        return true;
      }
    } catch (_ignored) {
    }
  }

  throw new Error(`Falha ao importar arquivo: ${filePath}`);
}

async function importFilesToBin(project, folderPath, targetBin) {
  const files = await listFilesOnly(folderPath);

  for (let i = 0; i < files.length; i += 1) {
    const file = files[i];
    try {
      const alreadyThere = await fileAlreadyImported(targetBin, file.path);
      if (alreadyThere) {
        continue;
      }

      await importFileToBin(project, file.path, targetBin);
      state.importedFiles += 1;
      renderState();
      log(`Importado: ${file.path}`, "info");
    } catch (err) {
      const message = err && err.message ? err.message : String(err);
      state.errors.push(message);
      renderState();
      log(message, "error");
    }
  }
}

async function importFolderRecursively(project, sourcePath, targetBin, rootFilesOnly) {
  await importFilesToBin(project, sourcePath, targetBin);

  if (rootFilesOnly === true) {
    return;
  }

  const subfolders = await listFoldersOnly(sourcePath);
  for (let i = 0; i < subfolders.length; i += 1) {
    const folder = subfolders[i];
    const subBin = await getOrCreateBin(targetBin, folder.name, project);
    await importFolderRecursively(project, folder.path, subBin, false);
  }
}

async function findNearestFolder(startPath, folderName) {
  let current = normalizePath(startPath);
  while (current) {
    const candidate = joinPath(current, folderName);
    if (await existsDirect(candidate)) {
      return candidate;
    }
    const parent = parentPath(current);
    if (!parent || parent === current) {
      break;
    }
    current = parent;
  }
  return null;
}

async function resolveProjectMediaFolders(projectRootPath) {
  const result = {
    footage: null,
    audio: null,
    thumb: null,
    global: null
  };

  for (let i = 0; i < TOP_LEVEL_FOLDERS.length; i += 1) {
    const folderName = TOP_LEVEL_FOLDERS[i];
    const candidate = joinPath(projectRootPath, folderName);
    if (await existsDirect(candidate)) {
      result[folderName.toLowerCase()] = candidate;
    }
  }

  if (!result.footage || !result.audio || !result.thumb) {
    const parent = parentPath(projectRootPath);
    if (parent) {
      for (let i = 0; i < TOP_LEVEL_FOLDERS.length; i += 1) {
        const folderName = TOP_LEVEL_FOLDERS[i];
        const key = folderName.toLowerCase();
        if (!result[key]) {
          const candidate = joinPath(parent, folderName);
          if (await existsDirect(candidate)) {
            result[key] = candidate;
          }
        }
      }
    }
  }

  const nearestContentFactory = await findNearestFolder(projectRootPath, "CONTENT_FACTORY");
  if (nearestContentFactory) {
    const globalPath = joinPath(nearestContentFactory, "GLOBAL");
    if (await existsDirect(globalPath)) {
      result.global = globalPath;
    }
  }

  return result;
}

async function ensureTopLevelBins(rootItem, project) {
  return {
    FOOTAGE: await getOrCreateBin(rootItem, "FOOTAGE", project),
    AUDIO: await getOrCreateBin(rootItem, "AUDIO", project),
    THUMB: await getOrCreateBin(rootItem, "THUMB", project),
    GLOBAL: await getOrCreateBin(rootItem, "GLOBAL", project)
  };
}

async function importGlobalWithHierarchy(project, globalFolderPath, globalBin) {
  await importFilesToBin(project, globalFolderPath, globalBin);

  const subfolders = await listFoldersOnly(globalFolderPath);
  for (let i = 0; i < subfolders.length; i += 1) {
    const folder = subfolders[i];
    const subBin = await getOrCreateBin(globalBin, folder.name, project);
    await importFolderRecursively(project, folder.path, subBin, false);
  }
}

const detectProjectAction = withBusy(async () => {
  log("Detectando projeto ativo...", "info");
  try {
    const project = await getActiveProjectSafe();
    const projectPath = await getProjectPath(project);

    if (!projectPath) {
      throw new Error("Projeto ativo sem caminho. Salve o .prproj e tente novamente.");
    }

    state.projectName = project.name || pathBasename(projectPath);
    renderState();
    log(`Projeto detectado: ${state.projectName}`, "info");
    log(`Caminho: ${projectPath}`, "info");
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    state.errors.push(message);
    renderState();
    log(message, "error");
  }
});

const runImportAction = withBusy(async () => {
  resetStats();
  log("Iniciando importacao inteligente de bins...");

  let project;
  let projectPath;
  let projectRoot;

  try {
    project = await getActiveProjectSafe();
    projectPath = await getProjectPath(project);
    if (!projectPath) {
      throw new Error("Projeto ativo sem caminho salvo. Salve o projeto no disco.");
    }

    projectRoot = pathDirname(projectPath);
    state.projectName = project.name || pathBasename(projectPath);
    renderState();
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    state.errors.push(message);
    renderState();
    log(message, "error");
    return;
  }

  try {
    const rootItem = await getRootItem(project);
    if (!rootItem) {
      throw new Error("Nao foi possivel acessar o rootItem do projeto.");
    }

    const folders = await resolveProjectMediaFolders(projectRoot);
    const bins = await ensureTopLevelBins(rootItem, project);

    if (folders.footage) {
      log(`FOOTAGE: ${folders.footage}`, "info");
      await importFolderRecursively(project, folders.footage, bins.FOOTAGE, false);
    } else {
      const warn = "Pasta FOOTAGE nao encontrada.";
      state.warnings.push(warn);
      log(warn, "warn");
    }

    if (folders.audio) {
      log(`AUDIO: ${folders.audio}`, "info");
      await importFolderRecursively(project, folders.audio, bins.AUDIO, false);
    } else {
      const warn = "Pasta AUDIO nao encontrada.";
      state.warnings.push(warn);
      log(warn, "warn");
    }

    if (folders.thumb) {
      log(`THUMB: ${folders.thumb}`, "info");
      await importFolderRecursively(project, folders.thumb, bins.THUMB, false);
    } else {
      const warn = "Pasta THUMB nao encontrada.";
      state.warnings.push(warn);
      log(warn, "warn");
    }

    if (folders.global) {
      log(`GLOBAL: ${folders.global}`, "info");
      await importGlobalWithHierarchy(project, folders.global, bins.GLOBAL);
    } else {
      const warn = "Pasta CONTENT_FACTORY/GLOBAL nao encontrada.";
      state.warnings.push(warn);
      log(warn, "warn");
    }

    log(
      `Concluido. Importados: ${state.importedFiles} | Bins criados: ${state.createdBins} | Erros: ${state.errors.length}`,
      state.errors.length > 0 ? "warn" : "info"
    );
  } catch (err) {
    const message = err && err.message ? err.message : String(err);
    state.errors.push(message);
    log(message, "error");
  } finally {
    renderState();
  }
});

async function copyLogToClipboard() {
  const lines = Array.from(refs.logBody.querySelectorAll(".log-line")).map((p) => p.textContent);
  if (lines.length === 0) {
    log("Log vazio, nada para copiar.", "warn");
    return;
  }

  const content = lines.join("\n");
  try {
    if (navigator && navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(content);
      log("Log copiado para a area de transferencia.", "info");
      return;
    }

    throw new Error("API de clipboard indisponivel no ambiente atual.");
  } catch (e) {
    log("Erro ao copiar log: " + (e && e.message ? e.message : String(e)), "error");
  }
}

function updateTheme(theme) {
  const heading = document.getElementById("plugin-heading");
  if (!heading) {
    return;
  }

  if (theme && typeof theme.includes === "function" && theme.includes("light")) {
    heading.style.color = "#f5f7fa";
  } else {
    heading.style.color = "#f5f7fa";
  }
}

document.theme.onUpdated.addListener((theme) => {
  updateTheme(theme);
});

const currentTheme = document.theme.getCurrent();
updateTheme(currentTheme);

document.addEventListener("DOMContentLoaded", initializeUi);
