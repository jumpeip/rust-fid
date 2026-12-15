// Run after auto-analysis with the Rust Function ID databases attached. When several library
// functions with identical code match (drop_glue for two types with the same layout, one generic
// method instantiated for two types), Ghidra's FID strips the generic arguments from the demangled
// v0 names to find a common name; for Rust that leaves just "<>". This script renames those
// functions to the path the candidates share, e.g. core::ptr::drop_glue, from the candidate list
// in the FID plate comment, and removes the leftover "<>" labels.
//@category FunctionID
//@menupath Tools.Function ID.Fix Rust FID names

import java.util.*;

import ghidra.app.script.GhidraScript;
import ghidra.app.util.NamespaceUtils;
import ghidra.app.util.demangler.DemangledObject;
import ghidra.app.util.demangler.DemanglerUtil;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Program;
import ghidra.program.model.symbol.*;

public class RustFidFixNames extends GhidraScript {

	@Override
	protected void run() throws Exception {
		int n = fix(currentProgram);
		println("RustFidFixNames: renamed " + n + " functions");
	}

	static boolean bad(String name) {
		return name.equals("<>") || name.startsWith("FID_conflict:<>") || name.equals("FID_conflict:");
	}

	/** path of a demangled Rust name without generic arguments: a::b::c::<T>::d -> [a, b, c] */
	static List<String> path(String dem) {
		// split on "::" outside <...>; "<A as B>" (a trait impl) stays one segment, "::<T>"
		// (generic arguments) and "Name<T>" arguments are dropped
		List<String> segs = new ArrayList<>();
		int depth = 0, start = 0;
		for (int i = 0; i < dem.length(); i++) {
			char c = dem.charAt(i);
			if (c == '<') depth++;
			else if (c == '>' && depth > 0) depth--;
			else if (depth == 0 && c == ':' && i + 1 < dem.length() && dem.charAt(i + 1) == ':') {
				segs.add(dem.substring(start, i));
				start = i + 2;
				i++;
			}
		}
		segs.add(dem.substring(start));
		List<String> out = new ArrayList<>();
		for (int k = 0; k < segs.size(); k++) {
			String p = segs.get(k).trim();
			if (p.isEmpty()) continue;
			if (p.startsWith("<")) {
				if (k > 0) continue;                         // ::<T> generic arguments
				p = p.replaceAll("\\s+", "_");                // <A as B> impl: keep, no spaces in names
			}
			else {
				int lt = p.indexOf('<');
				if (lt > 0) p = p.substring(0, lt);          // Name<T> -> Name
			}
			out.add(p);
		}
		return out;
	}

	static int fix(Program program) throws Exception {
		SymbolTable st = program.getSymbolTable();
		int renamed = 0;
		for (Function f : program.getFunctionManager().getFunctions(true)) {
			if (!bad(f.getName())) continue;
			Address a = f.getEntryPoint();
			String plate = program.getListing().getCodeUnitAt(a) == null ? null
				: program.getListing().getCodeUnitAt(a).getComment(ghidra.program.model.listing.CommentType.PLATE);
			if (plate == null || !plate.startsWith("Library Function")) continue;
			List<List<String>> paths = new ArrayList<>();
			for (String line : plate.split("\n")) {
				if (!line.startsWith(" ") || line.startsWith("  ")) continue;
				String nm = line.trim();
				if (nm.startsWith("_R") || nm.startsWith("_ZN") || nm.startsWith("__ZN")) {
					try {
						List<DemangledObject> d = DemanglerUtil.demangle(program, nm, a);
						if (d != null && !d.isEmpty()) nm = d.get(0).getOriginalDemangled();
					}
					catch (Exception e) {
						// keep the mangled name
					}
				}
				List<String> p = path(nm);
				if (!p.isEmpty()) paths.add(p);
			}
			if (paths.isEmpty()) continue;
			List<String> common = new ArrayList<>(paths.get(0));
			for (List<String> p : paths) {
				int k = 0;
				while (k < common.size() && k < p.size() && common.get(k).equals(p.get(k))) k++;
				common = new ArrayList<>(common.subList(0, k));
			}
			if (common.isEmpty()) continue;
			String name = common.get(common.size() - 1);
			Namespace ns = program.getGlobalNamespace();
			for (String seg : common.subList(0, common.size() - 1)) {   // one level each: "<a::B as c::D>" is one
				ns = st.getOrCreateNameSpace(ns, seg, SourceType.ANALYSIS);
			}
			f.setParentNamespace(ns);
			f.setName(name, SourceType.ANALYSIS);
			for (Symbol s : st.getSymbols(a)) {
				if (!s.isPrimary() && bad(s.getName())) s.delete();
			}
			renamed++;
		}
		return renamed;
	}
}
