/*
    Premiere Pro ExtendScript
    Auto-import project media into bins based on filesystem folders.

    Behavior:
    - Uses currently open Premiere project.
    - Finds project root from opened .prproj path.
    - Looks for FOOTAGE, AUDIO, THUMB relative to the project root.
    - Looks for CONTENT_FACTORY/GLOBAL by walking up parent folders.
    - Creates bins if missing.
    - Imports media without duplicating bins/files in the same bin.
    - Recreates subfolder hierarchy for AUDIO/THUMB/GLOBAL.
*/

(function () {
    var stats = {
        importedFiles: 0,
        createdBins: 0,
        errors: []
    };

    function normalizePath(path) {
        if (!path) {
            return "";
        }
        var p = String(path);
        p = p.replace(/\\/g, "/");
        var m = p.match(/^\/mnt\/([a-zA-Z])\/(.*)$/);
        if (m && m.length >= 3) {
            p = m[1].toUpperCase() + ":/" + m[2];
        }
        p = p.replace(/\/+/g, "/");
        return p;
    }

    function isHiddenName(name) {
        if (!name) {
            return false;
        }
        return name.charAt(0) === ".";
    }

    function findProjectRoot() {
        try {
            if (!app || !app.project) {
                stats.errors.push("Premiere app.project indisponivel.");
                return null;
            }

            var projectPath = app.project.path;
            if (!projectPath || String(projectPath).length === 0) {
                stats.errors.push("Projeto aberto sem caminho salvo. Salve o .prproj e execute novamente.");
                return null;
            }

            projectPath = normalizePath(projectPath);
            var projectFile = new File(projectPath);
            if (!projectFile.exists) {
                projectFile = new File(new File(projectPath).fsName);
            }

            if (!projectFile.exists) {
                stats.errors.push("Nao foi possivel localizar o arquivo do projeto: " + projectPath);
                return null;
            }

            var parentFolder = projectFile.parent;
            if (!parentFolder || !parentFolder.exists) {
                stats.errors.push("Nao foi possivel localizar a pasta do projeto.");
                return null;
            }

            return parentFolder;
        } catch (e) {
            stats.errors.push("Erro em findProjectRoot(): " + e);
            return null;
        }
    }

    function binExists(parentBin, binName) {
        if (!parentBin || !binName) {
            return null;
        }

        var childCount = parentBin.children ? parentBin.children.numItems : 0;
        for (var i = 0; i < childCount; i++) {
            var child = parentBin.children[i];
            if (child && child.type === ProjectItemType.BIN && child.name === binName) {
                return child;
            }
        }
        return null;
    }

    function getOrCreateBin(parentBin, binName) {
        try {
            var existing = binExists(parentBin, binName);
            if (existing) {
                return existing;
            }

            var created = parentBin.createBin(binName);
            if (created) {
                stats.createdBins += 1;
                return created;
            }

            stats.errors.push("Falha ao criar bin: " + binName);
            return null;
        } catch (e) {
            stats.errors.push("Erro em getOrCreateBin(" + binName + "): " + e);
            return null;
        }
    }

    function fileAlreadyImported(targetBin, fileObj) {
        if (!targetBin || !fileObj) {
            return false;
        }

        var targetFsName = normalizePath(fileObj.fsName).toLowerCase();
        var childCount = targetBin.children ? targetBin.children.numItems : 0;

        for (var i = 0; i < childCount; i++) {
            var child = targetBin.children[i];
            if (!child) {
                continue;
            }

            if (child.type !== ProjectItemType.BIN) {
                try {
                    var mediaPath = child.getMediaPath ? child.getMediaPath() : "";
                    if (mediaPath && mediaPath.length > 0) {
                        var normalizedMedia = normalizePath(mediaPath).toLowerCase();
                        if (normalizedMedia === targetFsName) {
                            return true;
                        }
                    }
                } catch (_ignored) {
                }
            }
        }

        return false;
    }

    function isLikelyValidMediaFile(fileObj) {
        if (!fileObj || !(fileObj instanceof File) || !fileObj.exists) {
            return false;
        }

        if (isHiddenName(fileObj.name)) {
            return false;
        }

        var lowerName = fileObj.name.toLowerCase();
        if (lowerName === "thumbs.db" || lowerName === ".ds_store") {
            return false;
        }
        if (lowerName.match(/\.(tmp|part|crdownload)$/)) {
            return false;
        }

        return true;
    }

    function listFilesOnly(folderObj) {
        var results = [];
        if (!folderObj || !folderObj.exists) {
            return results;
        }

        var entries = folderObj.getFiles();
        for (var i = 0; i < entries.length; i++) {
            if (entries[i] instanceof File && isLikelyValidMediaFile(entries[i])) {
                results.push(entries[i]);
            }
        }
        return results;
    }

    function listFoldersOnly(folderObj) {
        var results = [];
        if (!folderObj || !folderObj.exists) {
            return results;
        }

        var entries = folderObj.getFiles();
        for (var i = 0; i < entries.length; i++) {
            if (entries[i] instanceof Folder && !isHiddenName(entries[i].name)) {
                results.push(entries[i]);
            }
        }
        return results;
    }

    function importFilesToBin(folderObj, targetBin) {
        if (!folderObj || !folderObj.exists || !targetBin) {
            return;
        }

        var files = listFilesOnly(folderObj);
        for (var i = 0; i < files.length; i++) {
            var fileObj = files[i];
            try {
                if (fileAlreadyImported(targetBin, fileObj)) {
                    continue;
                }

                var imported = app.project.importFiles([fileObj.fsName], false, targetBin, false);
                if (imported) {
                    stats.importedFiles += 1;
                } else {
                    stats.errors.push("Falha ao importar arquivo: " + fileObj.fsName);
                }
            } catch (e) {
                stats.errors.push("Erro ao importar arquivo " + fileObj.fsName + ": " + e);
            }
        }
    }

    function importFolderRecursively(sourceFolder, targetBin, includeRootFilesOnly) {
        if (!sourceFolder || !sourceFolder.exists || !targetBin) {
            return;
        }

        importFilesToBin(sourceFolder, targetBin);

        if (includeRootFilesOnly === true) {
            return;
        }

        var subfolders = listFoldersOnly(sourceFolder);
        for (var i = 0; i < subfolders.length; i++) {
            var sub = subfolders[i];
            var subBin = getOrCreateBin(targetBin, sub.name);
            if (subBin) {
                importFolderRecursively(sub, subBin, false);
            }
        }
    }

    function findNearestFolder(startFolder, folderName) {
        var current = startFolder;
        while (current) {
            var direct = new Folder(normalizePath(current.fsName) + "/" + folderName);
            if (direct.exists) {
                return direct;
            }

            if (!current.parent || current.parent.fsName === current.fsName) {
                break;
            }
            current = current.parent;
        }
        return null;
    }

    function resolveProjectMediaFolders(projectRootFolder) {
        var result = { footage: null, audio: null, thumb: null, global: null };
        if (!projectRootFolder || !projectRootFolder.exists) {
            return result;
        }

        var projectRootPath = normalizePath(projectRootFolder.fsName);

        var footageA = new Folder(projectRootPath + "/FOOTAGE");
        var audioA = new Folder(projectRootPath + "/AUDIO");
        var thumbA = new Folder(projectRootPath + "/THUMB");

        if (footageA.exists) { result.footage = footageA; }
        if (audioA.exists) { result.audio = audioA; }
        if (thumbA.exists) { result.thumb = thumbA; }

        if (!result.footage || !result.audio || !result.thumb) {
            var parent = projectRootFolder.parent;
            if (parent && parent.exists) {
                var parentPath = normalizePath(parent.fsName);
                var footageB = new Folder(parentPath + "/FOOTAGE");
                var audioB = new Folder(parentPath + "/AUDIO");
                var thumbB = new Folder(parentPath + "/THUMB");

                if (!result.footage && footageB.exists) { result.footage = footageB; }
                if (!result.audio && audioB.exists) { result.audio = audioB; }
                if (!result.thumb && thumbB.exists) { result.thumb = thumbB; }
            }
        }

        var nearestContentFactory = findNearestFolder(projectRootFolder, "CONTENT_FACTORY");
        if (nearestContentFactory && nearestContentFactory.exists) {
            var global = new Folder(normalizePath(nearestContentFactory.fsName) + "/GLOBAL");
            if (global.exists) {
                result.global = global;
            }
        }

        return result;
    }

    function ensureTopLevelBins(rootItem) {
        return {
            FOOTAGE: getOrCreateBin(rootItem, "FOOTAGE"),
            AUDIO: getOrCreateBin(rootItem, "AUDIO"),
            THUMB: getOrCreateBin(rootItem, "THUMB"),
            GLOBAL: getOrCreateBin(rootItem, "GLOBAL")
        };
    }

    function importGlobalWithHierarchy(globalFolder, globalBin) {
        if (!globalFolder || !globalFolder.exists || !globalBin) {
            return;
        }

        importFilesToBin(globalFolder, globalBin);

        var subfolders = listFoldersOnly(globalFolder);
        for (var i = 0; i < subfolders.length; i++) {
            var sub = subfolders[i];
            var subBin = getOrCreateBin(globalBin, sub.name);
            if (subBin) {
                importFolderRecursively(sub, subBin, false);
            }
        }
    }

    function run() {
        if (!app || !app.project || !app.project.rootItem) {
            alert("Nenhum projeto aberto no Premiere.");
            return;
        }

        var projectRoot = findProjectRoot();
        if (!projectRoot) {
            alert("Falha ao localizar a raiz do projeto.\n\nErros:\n- " + stats.errors.join("\n- "));
            return;
        }

        var folders = resolveProjectMediaFolders(projectRoot);
        var bins = ensureTopLevelBins(app.project.rootItem);

        if (folders.footage && bins.FOOTAGE) {
            importFolderRecursively(folders.footage, bins.FOOTAGE, true);
        } else {
            stats.errors.push("Pasta FOOTAGE nao encontrada.");
        }

        if (folders.audio && bins.AUDIO) {
            importFolderRecursively(folders.audio, bins.AUDIO, false);
        } else {
            stats.errors.push("Pasta AUDIO nao encontrada.");
        }

        if (folders.thumb && bins.THUMB) {
            importFolderRecursively(folders.thumb, bins.THUMB, false);
        } else {
            stats.errors.push("Pasta THUMB nao encontrada.");
        }

        if (folders.global && bins.GLOBAL) {
            importGlobalWithHierarchy(folders.global, bins.GLOBAL);
        } else {
            stats.errors.push("Pasta CONTENT_FACTORY/GLOBAL nao encontrada.");
        }

        var message = "Importacao concluida.\n\n" +
            "Arquivos importados: " + stats.importedFiles + "\n" +
            "Bins criados: " + stats.createdBins + "\n" +
            "Erros: " + stats.errors.length;

        if (stats.errors.length > 0) {
            message += "\n\nDetalhes dos erros:\n- " + stats.errors.join("\n- ");
        }

        alert(message);
    }

    run();
})();
