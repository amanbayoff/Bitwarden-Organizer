# kotlinx.serialization is used only through the JsonElement tree API (no generated
# serializers), so no keep rules are required for it. Keep source names readable in
# crash traces of release builds.
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
