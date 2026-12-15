// Headless helper: registers Function ID databases before auto-analysis (-preScript,
// fidb:<file.fidb or a folder of .fidb files>) and, as -postScript (fidb:<same> report:<out.txt>),
// writes every function whose name came from analysis ("rva<TAB>name|all symbol names at the
// entry") and unregisters the databases again, so Ghidra's preferences are left as they were.
//@category FunctionID

import java.io.*;
import java.util.*;

import ghidra.app.script.GhidraScript;
import ghidra.feature.fid.db.*;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

public class RustFidAttach extends GhidraScript {

	static List<File> fidbs(File f) {
		List<File> out = new ArrayList<>();
		if (f.isDirectory()) {
			File[] fs = f.listFiles((d, n) -> n.toLowerCase().endsWith(".fidb"));
			if (fs != null) {
				Arrays.sort(fs);
				out.addAll(Arrays.asList(fs));
			}
		}
		else {
			out.add(f);
		}
		return out;
	}

	@Override
	protected void run() throws Exception {
		Map<String, String> args = new HashMap<>();
		for (String a : getScriptArgs()) {
			int i = a.indexOf(':');
			if (i > 0) args.put(a.substring(0, i), a.substring(i + 1));
		}
		List<File> dbFiles = fidbs(new File(args.get("fidb")));
		FidFileManager mgr = FidFileManager.getInstance();
		if (!args.containsKey("report")) {
			for (File dbFile : dbFiles) {
				FidFile f = mgr.addUserFidFile(dbFile);
				f.setActive(true);
				println("RustFidAttach: registered " + dbFile);
			}
			if ("true".equals(args.get("nodemangle"))) {   // scoring runs: keep the raw FID names
				for (String a : new String[] { "Demangler Rust", "Demangler GNU", "Demangler Microsoft" }) {
					try { setAnalysisOption(currentProgram, a, "false"); } catch (Exception e) { println("no option " + a); }
				}
			}
			return;
		}
		int n = 0;
		try (PrintWriter w = new PrintWriter(new FileWriter(args.get("report")))) {
			for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
				if (f.getSymbol().getSource() == SourceType.ANALYSIS || f.getSymbol().getSource() == SourceType.IMPORTED) {
					StringBuilder sb = new StringBuilder(f.getName(true));
					for (ghidra.program.model.symbol.Symbol s : currentProgram.getSymbolTable().getSymbols(f.getEntryPoint())) {
						sb.append('|').append(s.getName());
					}
					w.println(Long.toHexString(f.getEntryPoint().subtract(currentProgram.getImageBase())) + "\t" + sb);
					n++;
				}
			}
		}
		for (FidFile f : mgr.getUserAddedFiles()) {
			for (File dbFile : dbFiles) {
				if (new File(f.getPath()).equals(dbFile)) mgr.removeUserFile(f);
			}
		}
		println("RustFidAttach: " + n + " analysis-named functions reported (of " +
			currentProgram.getFunctionManager().getFunctionCount() + " functions); unregistered " + dbFiles.size() + " fidb(s)");
	}
}
