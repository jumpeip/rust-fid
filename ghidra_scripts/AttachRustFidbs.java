// Attaches every Rust Function ID database in a folder (default: the sigs folder next to this
// script's folder) to Ghidra and makes them active. Run once from the Script Manager; the
// databases then stay attached (Tools > Function ID > Choose active FidDbs to review). Ghidra
// queries all active databases during analysis, so the per-target files act as one.
//@category FunctionID
//@menupath Tools.Function ID.Attach Rust FID databases

import java.io.File;
import java.util.*;

import ghidra.app.script.GhidraScript;
import ghidra.feature.fid.db.*;

public class AttachRustFidbs extends GhidraScript {

	@Override
	protected void run() throws Exception {
		File dir = new File(getSourceFile().getParentFile().getParentFile().getFile(false), "sigs");
		String[] a = getScriptArgs();
		if (a.length > 0) {
			dir = new File(a[0]);
		}
		else if (!isRunningHeadless()) {
			dir = askDirectory("Folder with the Rust .fidb files", "Attach", dir);
		}
		File[] fs = dir.listFiles((d, n) -> n.toLowerCase().startsWith("rust") && n.toLowerCase().endsWith(".fidb"));
		if (fs == null || fs.length == 0) {
			printerr("no rust*.fidb in " + dir);
			return;
		}
		Arrays.sort(fs);
		FidFileManager mgr = FidFileManager.getInstance();
		Set<String> have = new HashSet<>();
		for (FidFile f : mgr.getUserAddedFiles()) {
			have.add(new File(f.getPath()).getCanonicalPath());
		}
		for (File f : fs) {
			FidFile ff = have.contains(f.getCanonicalPath()) ? findFile(mgr, f) : mgr.addUserFidFile(f);
			if (ff != null) {
				ff.setActive(true);
				println("active: " + f.getName());
			}
		}
	}

	private static FidFile findFile(FidFileManager mgr, File f) throws Exception {
		for (FidFile x : mgr.getUserAddedFiles()) {
			if (new File(x.getPath()).getCanonicalPath().equals(f.getCanonicalPath())) {
				return x;
			}
		}
		return null;
	}
}
