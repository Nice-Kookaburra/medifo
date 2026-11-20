
package com.example.multi_platform_ui

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

object SupplifoApiClient {

    private const val BASE_URL = "http://10.0.2.2:8000"

    suspend fun checkClaim(claim: String): String =
        withContext(Dispatchers.IO) {

            val connection = (
                URL("$BASE_URL/check").openConnection()
                    as HttpURLConnection
            )

            try {
                connection.requestMethod = "POST"
                connection.connectTimeout = 10000
                connection.readTimeout = 120000
                connection.doOutput = true
                connection.setRequestProperty(
                    "Content-Type",
                    "application/json"
                )

                val body = JSONObject().apply {
                    put("claim", claim)
                }

                connection.outputStream.use { stream ->
                    stream.write(
                        body.toString().toByteArray(Charsets.UTF_8)
                    )
                }

                val statusCode = connection.responseCode

                if (statusCode !in 200..299) {
                    throw Exception("HTTP $statusCode")
                }

                val response = connection.inputStream
                    .bufferedReader()
                    .use { it.readText() }

                val json = JSONObject(response)

                if (!json.optBoolean("ok", false)) {
                    return@withContext json.optString(
                        "message",
                        "Unable to check this claim."
                    )
                }

                json.optString(
                    "answer",
                    "No answer available."
                )

            } finally {
                connection.disconnect()
            }
        }
}
