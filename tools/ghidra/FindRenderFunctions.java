// Finds candidate rendering functions and writes their pseudocode, for a decompilation experiment.
// Level 0: functions with a reference into the graphics hardware (GS privileged registers 0x12000000-0x12001FFF, GIF 0x10003000-0x100037FF,
// VIF1 0x10003C00-0x10003FFF, DMAC channels 0x10008000-0x1000EFFF, VU1 memory 0x11008000-0x1100FFFF; ranges from the ps2-hardware skill).
// Level 1: the functions that call a level-0 one. Writes <out>/candidates.tsv (level, address, name, size in bytes, hardware references,
// callees at level 0) and, for the first N of each level (smallest first, at least 24 bytes), <out>/<address>.c with Ghidra's pseudocode.
// The output is derived from the game: it goes outside the repository. Only reads the program.
// Usage (headless, read-only): -postScript FindRenderFunctions.java <out_dir> [max_per_level]
// @category PS2
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.InstructionIterator;
import ghidra.program.model.symbol.Reference;

import java.io.File;
import java.io.PrintWriter;
import java.util.*;

public class FindRenderFunctions extends GhidraScript {
    private static boolean hardware(long a) {
        a &= 0xFFFFFFFFL;
        return (a >= 0x12000000L && a < 0x12002000L) || (a >= 0x10003000L && a < 0x10003800L) || (a >= 0x10003C00L && a < 0x10004000L)
            || (a >= 0x10008000L && a < 0x1000F000L) || (a >= 0x11008000L && a < 0x11010000L);
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) throw new IllegalArgumentException("usage: FindRenderFunctions.java <out_dir> [max_per_level]");
        File out = new File(args[0]);
        int max = args.length > 1 ? Integer.parseInt(args[1]) : 20;
        if (!out.isDirectory() && !out.mkdirs()) throw new IllegalStateException("cannot create " + out);

        Map<Function, Integer> level0 = new LinkedHashMap<>();
        FunctionIterator it = currentProgram.getFunctionManager().getFunctions(true);
        while (it.hasNext() && !monitor.isCancelled()) {
            Function f = it.next();
            int hits = 0;
            InstructionIterator ii = currentProgram.getListing().getInstructions(f.getBody(), true);
            while (ii.hasNext()) {
                Instruction ins = ii.next();
                for (Reference r : ins.getReferencesFrom())
                    if (hardware(r.getToAddress().getOffset())) hits++;
                // the hardware is not in Ghidra's memory map, so it makes no references there: count the LUI that load the upper half of
                // those regions instead (0x1000 DMAC/GIF/VIF, 0x1100 VU memory, 0x1200 GS; 0xB000/0xB100/0xB200 their uncached mirrors)
                if (ins.getMnemonicString().equalsIgnoreCase("lui")) {
                    for (int op = 0; op < ins.getNumOperands(); op++) {
                        ghidra.program.model.scalar.Scalar s = ins.getScalar(op);
                        if (s == null) continue;
                        long v = s.getUnsignedValue();
                        if (v > 0xFFFFL) v >>>= 16;
                        if (v == 0x1000L || v == 0x1100L || v == 0x1200L || v == 0xB000L || v == 0xB100L || v == 0xB200L) hits++;
                    }
                }
            }
            if (hits > 0) level0.put(f, hits);
        }
        Map<Function, Set<String>> level1 = new LinkedHashMap<>();
        for (Function f : level0.keySet())
            for (Function caller : f.getCallingFunctions(monitor))
                if (!level0.containsKey(caller)) level1.computeIfAbsent(caller, k -> new TreeSet<>()).add(f.getName());

        try (PrintWriter w = new PrintWriter(new File(out, "candidates.tsv"), "UTF-8")) {
            w.println("level\taddress\tname\tbytes\thw_refs\tlevel0_callees");
            for (Map.Entry<Function, Integer> e : level0.entrySet())
                w.println("0\t" + e.getKey().getEntryPoint() + "\t" + e.getKey().getName() + "\t" + e.getKey().getBody().getNumAddresses() + "\t" + e.getValue() + "\t");
            for (Map.Entry<Function, Set<String>> e : level1.entrySet())
                w.println("1\t" + e.getKey().getEntryPoint() + "\t" + e.getKey().getName() + "\t" + e.getKey().getBody().getNumAddresses() + "\t0\t" + String.join(",", e.getValue()));
        }

        DecompInterface ifc = new DecompInterface();
        ifc.openProgram(currentProgram);
        int written = 0;
        for (Collection<Function> group : Arrays.<Collection<Function>>asList(level0.keySet(), level1.keySet())) {
            List<Function> list = new ArrayList<>(group);
            list.removeIf(f -> f.getBody().getNumAddresses() < 24);
            list.sort(Comparator.comparingLong(f -> f.getBody().getNumAddresses()));
            for (int i = 0; i < list.size() && i < max; i++) {
                Function f = list.get(i);
                DecompileResults res = ifc.decompileFunction(f, 60, monitor);
                String c = res.decompileCompleted() ? res.getDecompiledFunction().getC() : "// decompile failed: " + res.getErrorMessage();
                try (PrintWriter w = new PrintWriter(new File(out, f.getEntryPoint().toString() + ".c"), "UTF-8")) {
                    w.println("// " + f.getName() + " at " + f.getEntryPoint() + ", " + f.getBody().getNumAddresses() + " bytes");
                    w.print(c);
                }
                written++;
            }
        }
        ifc.dispose();
        println("FindRenderFunctions: level0=" + level0.size() + " level1=" + level1.size() + " pseudocode files=" + written + " -> " + out);
    }
}
