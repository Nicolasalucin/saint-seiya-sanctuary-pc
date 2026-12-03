// Aplica a un programa de Ghidra los simbolos de config/symbols/*.csv (reproducible: el proyecto se puede reconstruir).
// Uso (headless): -postScript ApplySymbols.java <archivo.csv | carpeta> [...]
// Formato (con cabecera): address,name,kind,confidence,finding
//   address     hexadecimal (0x opcional)
//   name        nombre; puede estar vacio solo en kind=entry (se usa el nombre automatico de Ghidra)
//   kind        function | entry | label | data
//   confidence  alta | media | baja   (baja EXIGE que el nombre empiece con "maybe_", regla de la skill re-findings)
//   finding     id de docs/re/FINDINGS.md que respalda el simbolo (obligatorio salvo kind=entry)
// Es idempotente. Valida todos los archivos antes de aplicar: si alguna fila de cualquiera es invalida, falla sin aplicar NADA.
// @category PS2Recomp

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

import java.io.File;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class ApplySymbols extends GhidraScript {

    private static final class Row {
        int line;
        Address address;
        String name;
        String kind;
        String confidence;
        String finding;
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length == 0) {
            throw new IllegalArgumentException("Uso: ApplySymbols.java <archivo.csv | carpeta> [...]");
        }
        List<File> files = new ArrayList<>();
        for (String a : args) {
            File f = new File(a);
            if (f.isDirectory()) {
                File[] list = f.listFiles((d, n) -> n.toLowerCase().endsWith(".csv"));
                if (list != null) {
                    Arrays.sort(list);
                    files.addAll(Arrays.asList(list));
                }
            } else if (f.isFile()) {
                files.add(f);
            } else {
                throw new IllegalArgumentException("No existe: " + a);
            }
        }

        // Se valida TODO antes de aplicar nada: si cualquier archivo es invalido, el programa queda intacto.
        List<File> order = new ArrayList<>();
        List<List<Row>> parsed = new ArrayList<>();
        List<String> failures = new ArrayList<>();
        for (File f : files) {
            try {
                parsed.add(parse(f));
                order.add(f);
            } catch (IllegalArgumentException e) {
                failures.add(e.getMessage());
            }
        }
        if (!failures.isEmpty()) {
            throw new IllegalArgumentException(String.join("\n", failures));
        }

        int applied = 0;
        for (int i = 0; i < order.size(); i++) {
            for (Row r : parsed.get(i)) {
                apply(r);
                applied++;
            }
            println("ApplySymbols: " + order.get(i).getName() + " -> " + parsed.get(i).size() + " simbolos");
        }
        println("ApplySymbols: total aplicados = " + applied);
        // Las funciones nuevas pueden arrastrar codigo no descubierto (sus llamados): se reanaliza SOLO lo cambiado.
        if (applied > 0) {
            analyzeChanges(currentProgram);
            println("ApplySymbols: analyzeChanges terminado");
        }
    }

    private List<Row> parse(File file) throws Exception {
        List<String> lines = Files.readAllLines(file.toPath());
        List<Row> rows = new ArrayList<>();
        List<String> errors = new ArrayList<>();
        boolean header = true;
        for (int i = 0; i < lines.size(); i++) {
            String raw = lines.get(i).trim();
            if (raw.isEmpty() || raw.startsWith("#")) {
                continue;
            }
            if (header) {
                if (!raw.toLowerCase().startsWith("address,")) {
                    errors.add(file.getName() + ":" + (i + 1) + " falta la cabecera 'address,name,kind,confidence,finding'");
                }
                header = false;
                continue;
            }
            String[] c = raw.split(",", -1);
            if (c.length != 5) {
                errors.add(file.getName() + ":" + (i + 1) + " se esperaban 5 columnas y hay " + c.length);
                continue;
            }
            Row r = new Row();
            r.line = i + 1;
            r.name = c[1].trim();
            r.kind = c[2].trim().toLowerCase();
            r.confidence = c[3].trim().toLowerCase();
            r.finding = c[4].trim();
            String where = file.getName() + ":" + r.line;
            try {
                String hex = c[0].trim().toLowerCase();
                long off = Long.parseUnsignedLong(hex.startsWith("0x") ? hex.substring(2) : hex, 16);
                r.address = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(off);
            } catch (Exception e) {
                errors.add(where + " direccion invalida: " + c[0]);
                continue;
            }
            if (!currentProgram.getMemory().contains(r.address)) {
                errors.add(where + " la direccion " + r.address + " no esta en la memoria del programa");
            }
            if (!(r.kind.equals("function") || r.kind.equals("entry") || r.kind.equals("label") || r.kind.equals("data"))) {
                errors.add(where + " kind invalido: " + r.kind);
            }
            if (!(r.confidence.equals("alta") || r.confidence.equals("media") || r.confidence.equals("baja"))) {
                errors.add(where + " confidence invalida: " + r.confidence);
            }
            if (r.name.isEmpty() && !r.kind.equals("entry")) {
                errors.add(where + " solo kind=entry puede tener el nombre vacio");
            }
            if (r.confidence.equals("baja") && !r.name.isEmpty() && !r.name.startsWith("maybe_")) {
                errors.add(where + " confianza baja: el nombre debe empezar con 'maybe_' (" + r.name + ")");
            }
            if (!r.name.isEmpty() && !r.name.matches("[A-Za-z_][A-Za-z0-9_]*")) {
                errors.add(where + " nombre no valido como identificador: " + r.name);
            }
            if (r.finding.isEmpty() && !r.kind.equals("entry")) {
                errors.add(where + " falta el id del hallazgo (finding)");
            }
            rows.add(r);
        }
        if (!errors.isEmpty()) {
            throw new IllegalArgumentException("Simbolos invalidos, no se aplico nada de " + file.getName() + ":\n  " + String.join("\n  ", errors));
        }
        return rows;
    }

    private void apply(Row r) throws Exception {
        if (r.kind.equals("function") || r.kind.equals("entry")) {
            Function fn = getFunctionAt(r.address);
            if (fn == null) {
                if (getInstructionAt(r.address) == null) {
                    disassemble(r.address);
                }
                fn = createFunction(r.address, r.name.isEmpty() ? null : r.name);
                if (fn == null) {
                    throw new IllegalStateException("No se pudo crear la funcion en " + r.address);
                }
            } else if (!r.name.isEmpty() && !fn.getName().equals(r.name)) {
                fn.setName(r.name, SourceType.USER_DEFINED);
            }
        } else {
            createLabel(r.address, r.name, true, SourceType.USER_DEFINED);
        }
        if (!r.finding.isEmpty()) {
            setEOLComment(r.address, r.finding + " (confianza " + r.confidence + ")");
        }
    }
}
