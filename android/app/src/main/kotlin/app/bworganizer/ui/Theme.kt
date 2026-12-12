package app.bworganizer.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Graphite Dark palette - identical to the desktop app (app/ui/theme.py). */
object Palette {
    val BG = Color(0xFF17191D)
    val SIDEBAR = Color(0xFF1C1F24)
    val CARD = Color(0xFF22252B)
    val PANEL = Color(0xFF292D34)
    val BORDER = Color(0xFF343942)
    val TEXT = Color(0xFFF0EEE8)
    val TEXT_2 = Color(0xFF9299A3)
    val ACCENT = Color(0xFFFF914D)
    val ACCENT_PRESSED = Color(0xFFE87D3A)
    val SUCCESS = Color(0xFF48C78E)
    val WARNING = Color(0xFFF5B942)
    val ERROR = Color(0xFFE45D5D)
    val BLUE = Color(0xFF4F8CFF)
    val PURPLE = Color(0xFFB47CFF)
    val TEAL = Color(0xFF3FC1C9)

    fun hex(s: String): Color = runCatching {
        Color(0xFF000000 or s.removePrefix("#").toLong(16))
    }.getOrDefault(TEXT_2)

    fun status(status: String): Color = when (status) {
        "Approved", "OK", "Complete" -> SUCCESS
        "Rejected", "Marked for deletion" -> ERROR
        "Pending", "Duplicate", "Suggestion" -> WARNING
        "Passkey" -> PURPLE
        "Change proposed" -> ACCENT
        else -> TEXT_2
    }

    fun type(label: String): Color = when (label) {
        "Login" -> BLUE
        "Secure Note" -> PURPLE
        "Card" -> SUCCESS
        "Identity" -> TEAL
        "SSH Key" -> WARNING
        else -> TEXT_2
    }
}

private val colors = darkColorScheme(
    primary = Palette.ACCENT,
    onPrimary = Color(0xFF1B1209),
    secondary = Palette.BLUE,
    onSecondary = Color.White,
    tertiary = Palette.PURPLE,
    background = Palette.BG,
    onBackground = Palette.TEXT,
    surface = Palette.CARD,
    onSurface = Palette.TEXT,
    surfaceVariant = Palette.PANEL,
    onSurfaceVariant = Palette.TEXT_2,
    surfaceContainer = Palette.CARD,
    surfaceContainerHigh = Palette.PANEL,
    surfaceContainerHighest = Palette.PANEL,
    surfaceContainerLow = Palette.SIDEBAR,
    outline = Palette.BORDER,
    outlineVariant = Palette.BORDER,
    error = Palette.ERROR,
    onError = Color.White,
)

private val typography = Typography(
    headlineSmall = TextStyle(fontSize = 22.sp, fontWeight = FontWeight.SemiBold, color = Palette.TEXT),
    titleLarge = TextStyle(fontSize = 20.sp, fontWeight = FontWeight.SemiBold),
    titleMedium = TextStyle(fontSize = 16.sp, fontWeight = FontWeight.SemiBold),
    titleSmall = TextStyle(fontSize = 14.sp, fontWeight = FontWeight.SemiBold),
    bodyLarge = TextStyle(fontSize = 15.sp),
    bodyMedium = TextStyle(fontSize = 14.sp),
    bodySmall = TextStyle(fontSize = 12.sp),
    labelLarge = TextStyle(fontSize = 14.sp, fontWeight = FontWeight.Medium),
    labelMedium = TextStyle(fontSize = 12.sp, fontWeight = FontWeight.Medium),
    labelSmall = TextStyle(fontSize = 11.sp, fontWeight = FontWeight.Medium),
)

private val shapes = Shapes(
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
)

@Composable
fun BwoTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = colors, typography = typography, shapes = shapes, content = content)
}
