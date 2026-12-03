// Writes, for each given address, the pseudocode of the function that contains it plus its callers and callees.
// For one-off reverse engineering questions (which function does what). Only reads the program.
// The output is derived from the game: it goes outside the repository.
// Usage (headless, read-only): -postScript DecompileFunctions.java <out_dir> <hex_addr> [<hex_addr> ...]
// Writes <out>/<entry>.c (pseudocode, then "// callers:" and "// callees:" lines) and <out>/index.tsv
// (requested address, function entry, name, size, number of callers).
// @category PS2
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;

import java.io.File;
import java.io.PrintWriter;
import java.util.*;

public class DecompileFunctions extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) throw new IllegalArgumentException("usage: DecompileFunctions.java <out_dir> <hex_addr>...");
        File out = new File(args[0]);
        if (!out.isDirectory() && !out.mkdirs()) throw new IllegalStateException("cannot create " + out);

        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        try (PrintWriter idx = new PrintWriter(new File(out, "index.tsv"), "UTF-8")) {
            idx.println("requested\tentry\tname\tsize\tcallers");
            for (int i = 1; i < args.length; i++) {
                Address a = toAddr(Long.parseUnsignedLong(args[i].replaceFirst("^0[xX]", ""), 16));
                Function f = getFunctionContaining(a);
                if (f == null) {
                    idx.println(args[i] + "\t-\t(no function)\t0\t0");
                    println("no function contains " + a);
                    continue;
                }
                List<String> callers = new ArrayList<>();
                ReferenceIterator ri = currentProgram.getReferenceManager().getReferencesTo(f.getEntryPoint());
                while (ri.hasNext()) {
                    Reference r = ri.next();
                    Function c = getFunctionContaining(r.getFromAddress());
                    callers.add(r.getFromAddress() + " " + r.getReferenceType() + " in " + (c == null ? "?" : c.getName() + "@" + c.getEntryPoint()));
                }
                List<String> callees = new ArrayList<>();
                for (Function c : f.getCalledFunctions(monitor)) callees.add(c.getEntryPoint() + " " + c.getName());
                Collections.sort(callees);

                DecompileResults res = dec.decompileFunction(f, 120, monitor);
                String code = res.decompileCompleted() ? res.getDecompiledFunction().getC() : "// decompile failed: " + res.getErrorMessage() + "\n";
                try (PrintWriter w = new PrintWriter(new File(out, f.getEntryPoint().toString() + ".c"), "UTF-8")) {
                    w.println("// requested " + args[i] + "; function " + f.getName() + " @ " + f.getEntryPoint() + ", " + f.getBody().getNumAddresses() + " bytes");
                    w.print(code);
                    for (String s : callers) w.println("// caller: " + s);
                    for (String s : callees) w.println("// callee: " + s);
                }
                idx.println(args[i] + "\t" + f.getEntryPoint() + "\t" + f.getName() + "\t" + f.getBody().getNumAddresses() + "\t" + callers.size());
            }
        } finally {
            dec.dispose();
        }
    }
}
