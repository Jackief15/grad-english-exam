// Usage: ocr OUTDIR page.png...
// Writes <page>.txt (whole page, reading order) and <page>.strips.txt (overlapping strips,
// which recover lines that whole-page recognition sometimes skips).
import AppKit
import Foundation
import Vision

func recognize(_ image: CGImage) -> String {
  let request = VNRecognizeTextRequest()
  request.recognitionLevel = .accurate
  request.usesLanguageCorrection = false  // keep the paper's own typos
  request.recognitionLanguages = ["en-US"]
  do { try VNImageRequestHandler(cgImage: image, options: [:]).perform([request]) } catch { return "" }
  let lines = (request.results ?? []).sorted { a, b in
    abs(a.boundingBox.midY - b.boundingBox.midY) > 0.006
      ? a.boundingBox.midY > b.boundingBox.midY : a.boundingBox.minX < b.boundingBox.minX
  }
  return lines.compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
}

let out = CommandLine.arguments[1]
let paths = Array(CommandLine.arguments.dropFirst(2))
var failed = false
DispatchQueue.concurrentPerform(iterations: paths.count) { i in
  let url = URL(fileURLWithPath: paths[i])
  guard let image = NSImage(contentsOf: url)?.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    print("cannot read \(paths[i])")
    failed = true
    return
  }
  let base = out + "/" + url.deletingPathExtension().lastPathComponent
  let count = 6
  let height = image.height / count, overlap = image.height / 40
  let strips = (0..<count).compactMap { n -> String? in
    let y = max(0, n * height - overlap)
    return image.cropping(to: CGRect(x: 0, y: y, width: image.width, height: height + 2 * overlap)).map(recognize)
  }
  do {
    try recognize(image).write(toFile: base + ".txt", atomically: true, encoding: .utf8)
    try strips.joined(separator: "\n").write(toFile: base + ".strips.txt", atomically: true, encoding: .utf8)
  } catch {
    print("cannot write \(base): \(error)")
    failed = true
  }
}
exit(failed ? 1 : 0)
