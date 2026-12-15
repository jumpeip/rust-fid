// Adds one library to a Function ID database (created if missing) from programs in this
// project. Run headless as -postScript while processing any one program of the project:
//   fidb:<file.fidb> family:Rust version:1.80.0 variant:x86_64-pc-windows-msvc lang:x86:LE:32:default
//   programs:<name1+name2+...>   (domain file names in the project root; cmd.exe splits ",")
// The .fidb is registered with Ghidra only for the duration of the run.
//@category FunctionID

import java.io.File;
import java.util.*;

import ghidra.app.script.GhidraScript;
import ghidra.feature.fid.db.*;
import ghidra.feature.fid.service.*;
import ghidra.framework.model.*;

public class RustFidPopulate extends GhidraScript {

	@Override
	protected void run() throws Exception {
		Map<String, String> args = new HashMap<>();
		for (String a : getScriptArgs()) {
			int i = a.indexOf(':');
			if (i > 0) args.put(a.substring(0, i), a.substring(i + 1));
		}
		File dbFile = new File(args.get("fidb"));
		FidFileManager mgr = FidFileManager.getInstance();
		if (!dbFile.exists()) {
			mgr.createNewFidDatabase(dbFile);
		}
		boolean wasRegistered = false;
		for (FidFile f : mgr.getUserAddedFiles()) {
			if (new File(f.getPath()).equals(dbFile)) wasRegistered = true;
		}
		FidFile fidFile = mgr.addUserFidFile(dbFile);
		try {
			DomainFolder root = state.getProject().getProjectData().getRootFolder();
			List<DomainFile> files = new ArrayList<>();
			for (String n : args.get("programs").split("[+,]")) {
				DomainFile df = root.getFile(n);
				if (df == null) throw new IllegalArgumentException("no program " + n + " in project");
				files.add(df);
			}
			FidService service = new FidService();
			try (FidDB fidDb = fidFile.getFidDB(true)) {
				FidPopulateResult res = service.createNewLibraryFromPrograms(fidDb,
					args.get("family"), args.get("version"), args.get("variant"), files, null,
					new FidFilter(args.get("lang"), "", ""), null, null, monitor);
				fidDb.saveDatabase("Saving", monitor);
				println(String.format("RustFidPopulate: %s %s %s: attempted %d, added %d, excluded %d",
					args.get("family"), args.get("version"), args.get("variant"),
					res.getTotalAttempted(), res.getTotalAdded(), res.getTotalExcluded()));
				for (Map.Entry<FidPopulateResult.Disposition, Integer> e : res.getFailures().entrySet()) {
					println("  excluded " + e.getKey() + ": " + e.getValue());
				}
			}
		}
		finally {
			if (!wasRegistered) mgr.removeUserFile(fidFile);
		}
	}
}
