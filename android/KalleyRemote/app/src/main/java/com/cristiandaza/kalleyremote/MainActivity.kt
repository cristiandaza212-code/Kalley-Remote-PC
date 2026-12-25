package com.cristiandaza.kalleyremote

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val Ink = Color(0xFF11121A)
private val Panel = Color(0xFF202231)
private val Pink = Color(0xFFE7A6D0)
private val Lavender = Color(0xFFB9A6F4)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { KalleyRemoteApp() }
    }
}

@Composable
private fun KalleyRemoteApp() {
    var ip by remember { mutableStateOf("") }
    var code by remember { mutableStateOf("") }
    var status by remember { mutableStateOf("Sin conectar") }
    var showPair by remember { mutableStateOf(false) }

    MaterialTheme(colorScheme = darkColorScheme(
        primary = Pink, secondary = Lavender, background = Ink, surface = Panel
    )) {
        Surface(Modifier.fillMaxSize(), color = Ink) {
            Column(
                Modifier.fillMaxSize().padding(22.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.Tv, null, tint = Pink, modifier = Modifier.size(30.dp))
                    Spacer(Modifier.width(10.dp))
                    Text("KalleyRemote", fontSize = 25.sp, fontWeight = FontWeight.Bold, color = Color.White)
                }
                Text("Control para Google TV", color = Lavender, fontSize = 13.sp)
                Spacer(Modifier.height(22.dp))
                Card(colors = CardDefaults.cardColors(containerColor = Panel), shape = RoundedCornerShape(22.dp)) {
                    Column(Modifier.fillMaxWidth().padding(16.dp)) {
                        Text("Conectar a tu TV", color = Color.White, fontWeight = FontWeight.SemiBold)
                        Spacer(Modifier.height(10.dp))
                        OutlinedTextField(
                            value = ip, onValueChange = { ip = it },
                            label = { Text("Dirección IP de la TV") },
                            placeholder = { Text("192.168.1.100") },
                            singleLine = true, modifier = Modifier.fillMaxWidth(),
                            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal)
                        )
                        Spacer(Modifier.height(10.dp))
                        Button(
                            onClick = { status = if (ip.isBlank()) "Escribe la IP de tu TV" else "Interfaz lista; conexión pendiente de implementar" },
                            modifier = Modifier.fillMaxWidth()
                        ) { Icon(Icons.Default.Wifi, null); Spacer(Modifier.width(8.dp)); Text("Conectar") }
                        Text(status, color = Lavender, fontSize = 12.sp)
                    }
                }
                Spacer(Modifier.height(20.dp))
                Text("CONTROL", color = Lavender, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(12.dp))
                Dpad(
                    onUp = { status = "Control: arriba (protocolo pendiente)" },
                    onDown = { status = "Control: abajo (protocolo pendiente)" },
                    onLeft = { status = "Control: izquierda (protocolo pendiente)" },
                    onRight = { status = "Control: derecha (protocolo pendiente)" },
                    onOk = { status = "Control: OK (protocolo pendiente)" }
                )
                Spacer(Modifier.height(18.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ActionButton("Atrás", Icons.Default.ArrowBack) { status = "Atrás (protocolo pendiente)" }
                    ActionButton("Inicio", Icons.Default.Home) { status = "Inicio (protocolo pendiente)" }
                    ActionButton("Menú", Icons.Default.Settings) { status = "Menú (protocolo pendiente)" }
                }
                Spacer(Modifier.height(12.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    ActionButton("Vol −", Icons.Default.VolumeDown) { status = "Volumen − (protocolo pendiente)" }
                    ActionButton("Silencio", Icons.Default.VolumeOff) { status = "Silencio (protocolo pendiente)" }
                    ActionButton("Vol +", Icons.Default.VolumeUp) { status = "Volumen + (protocolo pendiente)" }
                }
                Spacer(Modifier.weight(1f))
                Text("Versión inicial · Android 6.0+", color = Color.Gray, fontSize = 11.sp)
            }
        }
    }
}

@Composable
private fun Dpad(
    onUp: () -> Unit, onDown: () -> Unit, onLeft: () -> Unit,
    onRight: () -> Unit, onOk: () -> Unit
) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        DpadButton(Icons.Default.KeyboardArrowUp, onUp)
        Row(verticalAlignment = Alignment.CenterVertically) {
            DpadButton(Icons.Default.KeyboardArrowLeft, onLeft)
            Button(
                onClick = onOk, modifier = Modifier.size(82.dp),
                shape = CircleShape, colors = ButtonDefaults.buttonColors(containerColor = Pink, contentColor = Ink)
            ) { Text("OK", fontWeight = FontWeight.Bold, fontSize = 18.sp) }
            DpadButton(Icons.Default.KeyboardArrowRight, onRight)
        }
        DpadButton(Icons.Default.KeyboardArrowDown, onDown)
    }
}

@Composable
private fun DpadButton(icon: androidx.compose.ui.graphics.vector.ImageVector, onClick: () -> Unit) {
    FilledIconButton(
        onClick = onClick, modifier = Modifier.size(58.dp),
        colors = IconButtonDefaults.filledIconButtonColors(containerColor = Panel, contentColor = Lavender)
    ) { Icon(icon, null, modifier = Modifier.size(32.dp)) }
}

@Composable
private fun ActionButton(label: String, icon: androidx.compose.ui.graphics.vector.ImageVector, onClick: () -> Unit) {
    FilledTonalButton(onClick = onClick, contentPadding = PaddingValues(horizontal = 12.dp, vertical = 10.dp)) {
        Icon(icon, null, modifier = Modifier.size(17.dp))
        Spacer(Modifier.width(5.dp))
        Text(label, fontSize = 12.sp)
    }
}
