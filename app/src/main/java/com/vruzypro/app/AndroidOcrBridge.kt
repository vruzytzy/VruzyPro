package com.vruzypro.app

import android.graphics.BitmapFactory
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit

object AndroidOcrBridge {
    @JvmStatic
    fun recognize(image: ByteArray): String {
        require(image.isNotEmpty()) { "Gambar kosong" }
        require(image.size <= 5_000_000) { "Gambar melebihi 5 MB" }

        val bitmap = BitmapFactory.decodeByteArray(image, 0, image.size)
            ?: throw IllegalArgumentException("Format gambar tidak dapat dibaca")
        val recognizer = TextRecognition.getClient(
            TextRecognizerOptions.DEFAULT_OPTIONS
        )

        try {
            val input = InputImage.fromBitmap(bitmap, 0)
            val result = Tasks.await(
                recognizer.process(input),
                90,
                TimeUnit.SECONDS
            )
            val words = JSONArray()

            for (block in result.textBlocks) {
                for (line in block.lines) {
                    for (element in line.elements) {
                        val box = element.boundingBox ?: continue
                        val text = element.text.trim()
                        if (text.isEmpty()) continue

                        words.put(
                            JSONObject()
                                .put("x", (box.left + box.right) / 2.0)
                                .put("y", box.top)
                                .put("text", text)
                        )
                    }
                }
            }

            return JSONObject()
                .put("width", bitmap.width)
                .put("height", bitmap.height)
                .put("words", words)
                .toString()
        } finally {
            recognizer.close()
            bitmap.recycle()
        }
    }
}
