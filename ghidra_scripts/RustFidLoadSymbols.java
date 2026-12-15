// Creates the named functions of a linked DLL built by tools/build_std.py (names from its .map).
// Run as -postScript on the import (with -noanalysis):  syms:<file.syms>
//@category FunctionID

import java.io.*;
import java.util.*;

import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.app.cmd.function.CreateFunctionCmd;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

public class RustFidLoadSymbols extends GhidraScript {

	@Override
	protected void run() throws Exception {
		Map<String, String> args = new HashMap<>();
		for (String a : getScriptArgs()) {
			int i = a.indexOf(':');
			if (i > 0) args.put(a.substring(0, i), a.substring(i + 1));
		}
		File syms = new File(args.get("syms"));
		Address base = currentProgram.getImageBase();
		Map<Address, String> names = new LinkedHashMap<>();
		AddressSet entries = new AddressSet();
		try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(syms), "ISO-8859-1"))) {
			String line;
			while ((line = r.readLine()) != null) {
				int t = line.indexOf('\t');
				if (t < 0) continue;
				Address a = base.add(Long.parseLong(line.substring(0, t), 16));
				names.put(a, line.substring(t + 1));
				entries.add(a);
			}
		}
		println("disassembling " + names.size() + " entry points");
		DisassembleCommand dis = new DisassembleCommand(entries, null, true);
		dis.applyTo(currentProgram, monitor);
		CreateFunctionCmd cf = new CreateFunctionCmd(entries, SourceType.IMPORTED);
		cf.applyTo(currentProgram, monitor);
		int ok = 0, missing = 0, bad = 0;
		for (Map.Entry<Address, String> e : names.entrySet()) {
			monitor.checkCancelled();
			Function f = getFunctionAt(e.getKey());
			if (f == null) {
				f = createFunction(e.getKey(), null);
			}
			if (f == null) { missing++; continue; }
			try {
				f.setName(e.getValue(), SourceType.IMPORTED);
				ok++;
			}
			catch (Exception ex) {
				bad++;
			}
		}
		println(String.format("RustFidLoadSymbols: %d named, %d no function, %d name errors", ok, missing, bad));
	}
}
