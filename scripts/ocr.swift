import Foundation
import Vision

// Frames are named with their half-second presentation timestamp.
let folder = URL(fileURLWithPath:CommandLine.arguments[1])
let files = try FileManager.default.contentsOfDirectory(at:folder, includingPropertiesForKeys:nil)
for file in files.sorted(by:{$0.path < $1.path}) where file.pathExtension == "png" {
    try autoreleasepool {
        let req = VNRecognizeTextRequest()
        req.recognitionLanguages = ["zh-Hans","en-US"]
        req.usesLanguageCorrection = true
        req.minimumTextHeight = 0.22
        req.customWords = Array(CommandLine.arguments.dropFirst(2))
        try VNImageRequestHandler(url:file).perform([req])
        let hits = req.results!.compactMap{$0.topCandidates(1).first}
        let words = hits.map{$0.string}.joined(separator:" ")
        let score = hits.map{$0.confidence}.min() ?? 0
        print("\(file.deletingPathExtension().lastPathComponent)\t\(score)\t\(words)")
        fflush(stdout)
    }
}
